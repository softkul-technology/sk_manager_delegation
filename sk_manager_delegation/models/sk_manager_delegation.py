# Part of SK Manager Delegation. License LGPL-3.
import logging

from odoo import api, fields, models, Command
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

ROLE_FIELD = 'res_user_access'  # provided by the optional insys_user_access module


class SkManagerDelegation(models.Model):
    _name = 'sk.manager.delegation'
    _description = 'Line Manager Delegation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'absent_employee_id'
    _order = 'start_date desc, id desc'

    absent_employee_id = fields.Many2one(
        'hr.employee', string='Delegator Manager', required=True, ondelete='cascade',
        help='Manager who will be away.')
    acting_employee_id = fields.Many2one(
        'hr.employee', string='Delegatee Manager', required=True, ondelete='restrict',
        help='Manager who covers the responsibilities during the period.')
    absent_user_id = fields.Many2one(
        'res.users', string='Delegator User', related='absent_employee_id.user_id', store=True)
    acting_user_id = fields.Many2one(
        'res.users', string='Delegatee User', related='acting_employee_id.user_id', store=True)
    start_date = fields.Date(string='From', required=True)
    end_date = fields.Date(string='To', required=True)
    status = fields.Selection(
        [
            ('waiting', 'Pending'),
            ('running', 'Active'),
            ('finished', 'Done'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status', default='waiting', tracking=True, copy=False)
    origin_leave_id = fields.Many2one(
        'hr.leave', string='Source Leave', readonly=True, ondelete='set null',
        help='Time off request this delegation comes from.')
    remarks = fields.Text(string='Notes')

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------
    @api.constrains('start_date', 'end_date')
    def _sk_check_period(self):
        today = fields.Date.context_today(self)
        for delegation in self:
            if not (delegation.start_date and delegation.end_date):
                continue
            if delegation.end_date < delegation.start_date:
                raise ValidationError(self.env._("End date must be on or after the start date."))
            if delegation.start_date < today < delegation.end_date:
                delegation.status = 'running'

    @api.constrains('absent_employee_id', 'acting_employee_id')
    def _sk_check_distinct_people(self):
        if any(d.absent_employee_id == d.acting_employee_id for d in self):
            raise ValidationError(self.env._(
                "The delegating manager and the acting manager must be different employees."))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _sk_team_members(self):
        """Employees managed or coached by the absent manager."""
        self.ensure_one()
        manager = self.absent_employee_id
        return self.env['hr.employee'].search(
            ['|', ('parent_id', '=', manager.id), ('coach_id', '=', manager.id)])

    def _sk_toggle_role_groups(self, enable):
        """Give (or take back) the groups the absent manager's role has and the
        acting manager's role lacks."""
        self.ensure_one()
        if ROLE_FIELD not in self.env['res.users']._fields:
            _logger.warning("Field res.users.%s not found (insys_user_access not installed): "
                            "role groups are not shared for delegation %s.", ROLE_FIELD, self.id)
            return
        giver, taker = self.absent_user_id, self.acting_user_id
        giver_role, taker_role = giver[ROLE_FIELD], taker[ROLE_FIELD]
        if not giver_role or not taker_role:
            raise UserError(self.env._('The delegator user or delegatee user must have a user role.'))
        missing_groups = giver_role.user_groups - taker_role.user_groups
        command = Command.link(taker.id) if enable else Command.unlink(taker.id)
        missing_groups.write({'user_ids': [command]})

    def _sk_notify(self, template_xmlid):
        template = self.env.ref(template_xmlid, raise_if_not_found=False)
        if template:
            for delegation in self:
                template.send_mail(delegation.id, force_send=True)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def button_start(self):
        """Link the team to this delegation so the acting manager gets access."""
        for delegation in self.filtered(lambda d: d.status == 'waiting'):
            delegation._sk_toggle_role_groups(enable=True)
            team = delegation._sk_team_members()
            if team:
                team.write({'sk_delegation_ids': [Command.link(delegation.id)]})
            delegation.status = 'running'
            delegation._sk_notify('sk_manager_delegation.sk_mail_delegation_started')

    def button_stop(self):
        """Unlink the team and take the temporary access back."""
        for delegation in self.filtered(lambda d: d.status == 'running'):
            team = delegation._sk_team_members()
            team.write({'sk_delegation_ids': [Command.unlink(delegation.id)]})
            delegation.status = 'finished'
            delegation._sk_toggle_role_groups(enable=False)
            delegation._sk_notify('sk_manager_delegation.sk_mail_delegation_ended')

    def button_abort(self):
        """Cancel the delegation, closing it first when it is running."""
        for delegation in self:
            if delegation.status == 'running':
                delegation.button_stop()
            if delegation.status in ('waiting', 'finished'):
                delegation.status = 'cancelled'

    # ------------------------------------------------------------------
    # Scheduler
    # ------------------------------------------------------------------
    @api.model
    def _sk_cron_refresh_status(self):
        today = fields.Date.context_today(self)
        self.search([
            ('status', '=', 'waiting'),
            ('start_date', '<=', today),
            ('end_date', '>=', today),
        ]).button_start()
        self.search([
            ('status', '=', 'running'),
            ('end_date', '<', today),
        ]).button_stop()
