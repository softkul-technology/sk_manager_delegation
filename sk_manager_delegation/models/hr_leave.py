# Part of SK Manager Delegation. License LGPL-3.
from odoo import api, fields, models

from .leave_rule_domains import ACTING_RULE_DOMAINS

SYNC_TRIGGER_FIELDS = {'sk_acting_employee_id', 'request_date_from', 'request_date_to', 'state'}


class HrLeave(models.Model):
    _inherit = 'hr.leave'

    sk_acting_employee_id = fields.Many2one('hr.employee', string='Delegate Employee')

    # ------------------------------------------------------------------
    # Delegation lifecycle driven by the time off
    # ------------------------------------------------------------------
    def _sk_linked_delegation(self):
        self.ensure_one()
        return self.env['sk.manager.delegation'].sudo().search(
            [('origin_leave_id', '=', self.id)], limit=1)

    def _sk_delegation_values(self):
        self.ensure_one()
        return {
            'absent_employee_id': self.employee_id.id,
            'acting_employee_id': self.sk_acting_employee_id.id,
            'start_date': self.request_date_from,
            'end_date': self.request_date_to,
        }

    @api.constrains('state')
    def _sk_ensure_delegation_on_approval(self):
        for leave in self.filtered(lambda lv: lv.state == 'validate' and lv.sk_acting_employee_id):
            values = leave._sk_delegation_values()
            delegation = leave._sk_linked_delegation()
            if delegation:
                delegation.write(values)
            else:
                values['origin_leave_id'] = leave.id
                self.env['sk.manager.delegation'].sudo().create(values)

    def write(self, vals):
        result = super().write(vals)
        if SYNC_TRIGGER_FIELDS & set(vals):
            self._sk_resync_delegations()
        return result

    def _sk_resync_delegations(self):
        for leave in self:
            delegation = leave._sk_linked_delegation()
            if leave.state in ('cancel', 'expired'):
                if delegation.status in ('waiting', 'running'):
                    delegation.button_abort()
                continue
            if leave.sk_acting_employee_id and delegation:
                delegation.write(leave._sk_delegation_values())

    def button_open_sk_delegation(self):
        self.ensure_one()
        delegation = self.env['sk.manager.delegation'].search(
            [('origin_leave_id', '=', self.id)], limit=1)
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
    # Access: acting managers behave like the employee's approver
    # ------------------------------------------------------------------
    def _get_employee_domain(self):
        uid = self.env.uid
        domain = [
            ('active', '=', True),
            ('company_id', 'in', self.env.companies.ids),
        ]
        if not self.env.user.has_group('hr_holidays.group_hr_holidays_user'):
            domain += [
                '|', '|',
                ('user_id', '=', uid),
                ('leave_manager_id', '=', uid),
                ('sk_acting_user_ids', 'in', [uid]),
            ]
        return domain

    @api.depends_context('uid')
    @api.depends('state', 'employee_id', 'department_id')
    def _compute_can_approve(self):
        super()._compute_can_approve()
        user = self.env.user
        is_officer = user.has_group('hr_holidays.group_hr_holidays_user')
        is_manager = user.has_group('hr_holidays.group_hr_holidays_manager')
        for leave in self:
            employee = leave.employee_id
            if employee == user.employee_id and user != employee.leave_manager_id and not is_officer:
                leave.can_approve = False
            elif leave.validation_type == 'nt_workflow' and leave.state == 'pm_approve':
                leave.can_approve = True
            elif leave.validation_type == 'nt_workflow' and leave.state == 'confirm':
                leave.can_approve = (
                    user == employee.parent_id.user_id
                    or user in employee.sk_acting_user_ids
                    or is_officer
                    or is_manager
                )

    @api.model
    def _sk_apply_delegate_rules(self):
        """Extend the hr_holidays record rules so acting managers get access."""
        for rule_xmlid, acting_domain in ACTING_RULE_DOMAINS.items():
            rule = self.env.ref(rule_xmlid, raise_if_not_found=False)
            if rule:
                rule.sudo().domain_force = acting_domain
