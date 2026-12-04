# Part of Manager Delegation. License LGPL-3.
import logging
from collections.abc import Collection

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

SYNC_TRIGGER_FIELDS = {
    'state', 'sk_acting_employee_id', 'employee_id',
    'request_date_from', 'request_date_to', 'date_from', 'date_to',
}
ATTACHMENT_ONLY_FIELDS = {'attachment_ids', 'supported_attachment_ids', 'message_main_attachment_id'}


class HrLeave(models.Model):
    _name = 'hr.leave'
    _inherit = ['hr.leave', 'sk.delegation.mixin']

    sk_acting_employee_id = fields.Many2one(
        'hr.employee', string='Delegate Employee',
        help='Colleague who manages your team while you are away. A delegation is created when '
             'this time off is approved.')
    sk_delegated_to_me = fields.Boolean(
        string='Delegated to Me', compute='_compute_sk_delegated_to_me',
        search='_search_sk_delegated_to_me')

    # ------------------------------------------------------------------
    # "Delegated to me" (used by the acting manager's menu)
    # ------------------------------------------------------------------
    @api.depends_context('uid')
    def _compute_sk_delegated_to_me(self):
        acting = self._sk_acting_records()
        for leave in self:
            leave.sk_delegated_to_me = leave in acting

    def _search_sk_delegated_to_me(self, operator, value):
        if operator not in ('in', '='):
            return NotImplemented
        values = value if isinstance(value, Collection) and not isinstance(value, str) else [value]
        team_ids = self._sk_delegated_team().ids
        if True in values:
            return [('employee_id', 'in', team_ids)]
        return [('employee_id', 'not in', team_ids)]

    # ------------------------------------------------------------------
    # Delegation lifecycle driven by the time off
    # ------------------------------------------------------------------
    def _sk_linked_delegation(self):
        self.ensure_one()
        return self.env['sk.manager.delegation'].sudo().search(
            [('origin_leave_id', '=', self.id)], order='id desc', limit=1)

    def _sk_delegation_values(self):
        self.ensure_one()
        return {
            'absent_employee_id': self.employee_id.id,
            'acting_employee_id': self.sk_acting_employee_id.id,
            'start_date': self.request_date_from,
            'end_date': self.request_date_to,
        }

    def _sk_sync_delegation(self):
        for leave in self:
            delegation = leave._sk_linked_delegation()
            open_delegation = delegation if delegation.status in ('waiting', 'running') else delegation.browse()
            if leave.state != 'validate' or not leave.sk_acting_employee_id:
                # refused, cancelled, back to approval or delegate removed
                open_delegation.button_abort()
                continue
            values = leave._sk_delegation_values()
            if open_delegation:
                current = {
                    'absent_employee_id': open_delegation.absent_employee_id.id,
                    'acting_employee_id': open_delegation.acting_employee_id.id,
                    'start_date': open_delegation.start_date,
                    'end_date': open_delegation.end_date,
                }
                changes = {key: value for key, value in values.items() if current[key] != value}
                if changes:
                    open_delegation.write(changes)
            else:
                open_delegation = self.env['sk.manager.delegation'].sudo().create(
                    dict(values, origin_leave_id=leave.id))
            if open_delegation.acting_user_id:
                open_delegation._sk_activate_if_due()
            else:
                _logger.warning("Delegation %s: delegatee %s has no user, left pending.",
                                open_delegation.id, open_delegation.acting_employee_id.name)

    @api.model_create_multi
    def create(self, vals_list):
        leaves = super().create(vals_list)
        leaves.filtered(lambda lv: lv.state == 'validate' and lv.sk_acting_employee_id)._sk_sync_delegation()
        return leaves

    def write(self, vals):
        target = self
        if self._sk_needs_acting_manager_bypass(vals):
            # Odoo only lets the employee's own leave manager modify a time off that already
            # began; the acting manager gets the same right (access is checked first).
            self.check_access('write')
            target = self.sudo()
        result = super(HrLeave, target).write(vals)
        if SYNC_TRIGGER_FIELDS & set(vals):
            self._sk_sync_delegation()
        return result

    def _sk_needs_acting_manager_bypass(self, vals):
        user = self.env.user
        if self.env.is_superuser() or user.has_group('hr_holidays.group_hr_holidays_user'):
            return False
        if not (set(vals) - ATTACHMENT_ONLY_FIELDS) or any(lv.state == 'cancel' for lv in self):
            return False
        today = fields.Date.today()
        blocked = self.filtered(
            lambda lv: lv.date_from and lv.date_from.date() < today
            and lv.employee_id.leave_manager_id != user
            and lv.state not in ('confirm', 'draft'))
        return bool(blocked) and blocked == blocked._sk_acting_records()

    def button_open_sk_delegation(self):
        self.ensure_one()
        delegation = self._sk_linked_delegation()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sk.manager.delegation',
            'res_id': delegation.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'new',
            'context': {
                'default_absent_employee_id': self.employee_id.id,
                'default_acting_employee_id': self.sk_acting_employee_id.id,
                'default_start_date': self.request_date_from,
                'default_end_date': self.request_date_to,
                'default_origin_leave_id': self.id,
            },
        }

    # ------------------------------------------------------------------
    # Acting manager = time off manager of the delegated team
    # ------------------------------------------------------------------
    def _get_employee_domain(self):
        domain = [
            ('active', '=', True),
            ('company_id', 'in', self.env.companies.ids),
        ]
        if not self.env.user.has_group('hr_holidays.group_hr_holidays_user'):
            domain += [
                '|', '|',
                ('user_id', '=', self.env.uid),
                ('leave_manager_id', '=', self.env.uid),
                ('id', 'in', self._sk_delegated_team().ids),
            ]
        return domain

    def _get_next_states_by_state(self):
        states = super()._get_next_states_by_state()
        user = self.env.user
        if (user.has_group('hr_holidays.group_hr_holidays_user')
                or self.employee_id.leave_manager_id == user
                or self.employee_id in user.employee_ids
                or not self._sk_acting_records()):
            return states
        # same transitions Odoo gives the employee's time off manager
        validation_type = self.validation_type
        if validation_type != 'hr':
            states['confirm'].add('refuse')
            states['validate'].add('refuse')
        if validation_type == 'both':
            states['confirm'].add('validate1')
            states['validate1'].add('refuse')
        elif validation_type == 'manager':
            states['confirm'].add('validate')
            states['refuse'].add('validate')
        return states

    def _check_double_validation_rules(self, employees, state):
        if state == 'validate1':
            employees -= self._sk_delegated_team()
        return super()._check_double_validation_rules(employees, state)

    @api.depends_context('uid')
    def _compute_description(self):
        super()._compute_description()
        for leave in self._sk_acting_records():
            leave.name = leave.sudo().private_name

    def _inverse_description(self):
        super()._inverse_description()
        for leave in self._sk_acting_records():
            leave.sudo().private_name = leave.name

    def _get_responsible_for_approval(self):
        responsible = super()._get_responsible_for_approval()
        if self.validation_type == 'manager' or (self.validation_type == 'both' and self.state == 'confirm'):
            responsible = self._sk_acting_users() | responsible
        return responsible

    @api.depends('state', 'employee_id', 'department_id')
    def _compute_can_approve(self):
        super()._compute_can_approve()
        # compatibility with the custom 'nt_workflow' validation type (not part of Odoo)
        nt_leaves = self.filtered(lambda lv: lv.validation_type == 'nt_workflow'
                                  and lv.state in ('confirm', 'pm_approve'))
        if not nt_leaves:
            return
        user = self.env.user
        privileged = user.has_group('hr_holidays.group_hr_holidays_user')
        acting = nt_leaves._sk_acting_records()
        for leave in nt_leaves:
            if leave.employee_id == user.employee_id and user != leave.employee_id.leave_manager_id and not privileged:
                leave.can_approve = False
            elif leave.state == 'pm_approve':
                leave.can_approve = True
            else:
                leave.can_approve = user == leave.employee_id.parent_id.user_id or leave in acting or privileged
