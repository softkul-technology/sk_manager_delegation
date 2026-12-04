# Part of Manager Delegation. License LGPL-3.
import logging

from markupsafe import Markup

from odoo import api, fields, models, Command
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

ROLE_FIELD = 'res_user_access'  # optional, provided by a user-role module (e.g. insys_user_access)
RESTART_FIELDS = {'absent_employee_id', 'acting_employee_id', 'scope_ids'}
# Groups that are never handed over by a delegation, whatever the role says.
PROTECTED_GROUP_XMLIDS = ('base.group_system', 'base.group_erp_manager')


class SkManagerDelegation(models.Model):
    _name = 'sk.manager.delegation'
    _description = 'Line Manager Delegation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'absent_employee_id'
    _order = 'start_date desc, id desc'

    absent_employee_id = fields.Many2one(
        'hr.employee', string='Delegator Manager', required=True, ondelete='cascade', tracking=True,
        help='Manager who will be away. Their direct reports (Manager field) form the delegated team.')
    acting_employee_id = fields.Many2one(
        'hr.employee', string='Delegatee Manager', required=True, ondelete='restrict', tracking=True,
        help='Colleague who receives the manager rights during the period. Needs a user.')
    absent_user_id = fields.Many2one(
        'res.users', string='Delegator User', related='absent_employee_id.user_id', store=True)
    acting_user_id = fields.Many2one(
        'res.users', string='Delegatee User', related='acting_employee_id.user_id', store=True)
    start_date = fields.Date(string='From', required=True, tracking=True)
    end_date = fields.Date(string='To', required=True, tracking=True)
    status = fields.Selection(
        [
            ('waiting', 'Pending'),
            ('running', 'Active'),
            ('finished', 'Done'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status', default='waiting', required=True, tracking=True, copy=False)
    scope_ids = fields.Many2many(
        'sk.delegation.scope', 'sk_delegation_scope_rel', 'delegation_id', 'scope_id',
        string='Delegated Applications', default=lambda self: self._sk_default_scopes(),
        help='Applications in which the delegatee acts as manager of the team.')
    origin_leave_id = fields.Many2one(
        'hr.leave', string='Source Time Off', readonly=True, ondelete='set null', copy=False)
    remarks = fields.Text(string='Notes')

    # Live state while running (also recorded in the snapshots)
    team_employee_ids = fields.Many2many(
        'hr.employee', 'sk_delegation_employee_rel', 'delegation_id', 'employee_id',
        string='Delegated Team', readonly=True, copy=False,
        help='Employees linked at activation. Unlinked exactly as recorded when the delegation ends.')
    required_group_ids = fields.Many2many(
        'res.groups', 'sk_delegation_required_group_rel', 'delegation_id', 'group_id',
        string='Groups Needed', readonly=True, copy=False,
        help='Groups the delegatee needs while this delegation runs.')
    granted_group_ids = fields.Many2many(
        'res.groups', 'sk_delegation_granted_group_rel', 'delegation_id', 'group_id',
        string='Groups Added', readonly=True, copy=False,
        help='Groups this delegation actually added to the delegatee; only these are removed at the end.')
    activated_on = fields.Datetime(readonly=True, copy=False)
    deactivated_on = fields.Datetime(readonly=True, copy=False)
    snapshot_ids = fields.One2many('sk.delegation.snapshot', 'delegation_id', string='Access Snapshots', readonly=True)
    snapshot_count = fields.Integer(compute='_compute_snapshot_count')

    @api.model
    def _sk_default_scopes(self):
        return self.env['sk.delegation.scope'].search([])

    @api.depends('snapshot_ids')
    def _compute_snapshot_count(self):
        for delegation in self:
            delegation.snapshot_count = len(delegation.snapshot_ids)

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------
    @api.constrains('start_date', 'end_date')
    def _sk_check_period(self):
        for delegation in self:
            if delegation.start_date and delegation.end_date and delegation.end_date < delegation.start_date:
                raise ValidationError(self.env._("End date must be on or after the start date."))

    @api.constrains('absent_employee_id', 'acting_employee_id')
    def _sk_check_distinct_people(self):
        if any(d.absent_employee_id == d.acting_employee_id for d in self):
            raise ValidationError(self.env._(
                "The delegating manager and the acting manager must be different employees."))

    @api.constrains('absent_employee_id', 'start_date', 'end_date', 'status')
    def _sk_check_overlap(self):
        for delegation in self.filtered(lambda d: d.status in ('waiting', 'running')):
            clash = self.search_count([
                ('id', '!=', delegation.id),
                ('absent_employee_id', '=', delegation.absent_employee_id.id),
                ('status', 'in', ('waiting', 'running')),
                ('start_date', '<=', delegation.end_date),
                ('end_date', '>=', delegation.start_date),
            ])
            if clash:
                raise ValidationError(self.env._(
                    "%(manager)s already has a pending or active delegation overlapping these dates.",
                    manager=delegation.absent_employee_id.name))

    # ------------------------------------------------------------------
    # Lookups used by the mixin, record rules and other models
    # ------------------------------------------------------------------
    @api.model
    def _sk_running_domain(self, model_name):
        return [('status', '=', 'running'), ('scope_ids.model', '=', model_name)]

    @api.model
    def _sk_team_of_acting_user(self, user, model_name):
        delegations = self.sudo().search(
            self._sk_running_domain(model_name) + [('acting_user_id', '=', user.id)])
        return delegations.team_employee_ids

    @api.model
    def _sk_acting_users_of_employee(self, employee, model_name):
        if not employee:
            return self.env['res.users']
        delegations = self.sudo().search(
            self._sk_running_domain(model_name) + [('team_employee_ids', 'in', employee.ids)])
        return delegations.acting_user_id

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _sk_direct_reports(self):
        """Direct reports (Manager field) of the absent manager, minus the delegatee."""
        self.ensure_one()
        return self.env['hr.employee'].sudo().search([
            ('parent_id', '=', self.absent_employee_id.id),
            ('id', '!=', self.acting_employee_id.id),
        ])

    def _sk_protected_groups(self):
        protected = self.env['res.groups']
        for xmlid in PROTECTED_GROUP_XMLIDS:
            protected |= self.env.ref(xmlid, raise_if_not_found=False) or self.env['res.groups']
        return protected

    def _sk_needed_groups(self):
        """Carrier group + groups of the absent manager's role missing from the delegatee's role."""
        self.ensure_one()
        groups = self.env.ref('sk_manager_delegation.group_sk_acting_manager')
        users = self.env['res.users'].sudo()
        if ROLE_FIELD in users._fields:
            giver_role = self.absent_user_id.sudo()[ROLE_FIELD]
            taker_role = self.acting_user_id.sudo()[ROLE_FIELD]
            if giver_role and taker_role:
                groups |= giver_role.user_groups - taker_role.user_groups
            elif self.absent_user_id:
                _logger.info("Delegation %s: delegator or delegatee has no user role, only the "
                             "acting-manager group is granted.", self.id)
        protected = self._sk_protected_groups()
        # never hand over admin rights, directly or through implied groups
        return groups.filtered(lambda g: not (g.all_implied_ids & protected))

    def _sk_take_snapshot(self, event, team, changed_groups, groups_before):
        self.ensure_one()
        user = self.acting_user_id.sudo()
        return self.env['sk.delegation.snapshot'].sudo().create({
            'delegation_id': self.id,
            'event': event,
            'user_id': user.id,
            'team_employee_ids': [Command.set(team.ids)],
            'groups_before_ids': [Command.set(groups_before.ids)],
            'groups_changed_ids': [Command.set(changed_groups.ids)],
            'groups_after_ids': [Command.set(user.group_ids.ids)],
        })

    def _sk_notify(self, template_xmlid):
        template = self.env.ref(template_xmlid, raise_if_not_found=False)
        if template:
            for delegation in self:
                template.sudo().send_mail(delegation.id, force_send=True)

    def _sk_scoped_records(self, team):
        """Records of every delegated model belonging to ``team`` that wait for a manager."""
        self.ensure_one()
        result = []
        if 'hr.leave' in self.scope_ids.mapped('model') and team:
            leaves = self.env['hr.leave'].sudo().search([
                ('employee_id', 'in', team.ids),
                ('state', '=', 'confirm'),
                ('validation_type', 'in', ('manager', 'both')),
            ])
            result.append(leaves)
        return result

    def _sk_add_approval_todos(self, team):
        """Give the delegatee the approval to-dos of the team's pending requests."""
        self.ensure_one()
        activity_type = self.env.ref('hr_holidays.mail_act_leave_approval', raise_if_not_found=False)
        if not activity_type:
            return
        for records in self._sk_scoped_records(team):
            for record in records:
                already = record.activity_ids.filtered(
                    lambda a: a.user_id == self.acting_user_id and a.activity_type_id == activity_type)
                if not already:
                    record.activity_schedule(
                        'hr_holidays.mail_act_leave_approval',
                        user_id=self.acting_user_id.id,
                        note=self.env._('Delegated by %(manager)s', manager=self.absent_employee_id.name),
                    )

    def _sk_remove_approval_todos(self, team):
        self.ensure_one()
        activity_type = self.env.ref('hr_holidays.mail_act_leave_approval', raise_if_not_found=False)
        if not activity_type or not team:
            return
        # keep the to-dos of employees still covered by another running delegation of the same user
        still_covered = self.sudo().search([
            ('id', '!=', self.id), ('status', '=', 'running'), ('acting_user_id', '=', self.acting_user_id.id),
        ]).team_employee_ids
        released = team - still_covered
        if not released:
            return
        self.env['mail.activity'].sudo().search([
            ('res_model', '=', 'hr.leave'),
            ('res_id', 'in', self.env['hr.leave'].sudo().search([('employee_id', 'in', released.ids)]).ids),
            ('user_id', '=', self.acting_user_id.id),
            ('activity_type_id', '=', activity_type.id),
        ]).unlink()

    # ------------------------------------------------------------------
    # Activation / deactivation
    # ------------------------------------------------------------------
    def _sk_activate(self):
        for delegation in self:
            if delegation.status != 'waiting':
                continue
            if not delegation.acting_user_id:
                raise UserError(self.env._(
                    "%(employee)s has no user, so they cannot act as manager.",
                    employee=delegation.acting_employee_id.name))
            user = delegation.acting_user_id.sudo()
            groups_before = user.group_ids
            needed = delegation._sk_needed_groups()
            to_add = needed - user.all_group_ids
            if to_add:
                user.write({'group_ids': [Command.link(g.id) for g in to_add]})
            team = delegation._sk_direct_reports()
            delegation.sudo().write({
                'team_employee_ids': [Command.set(team.ids)],
                'required_group_ids': [Command.set(needed.ids)],
                'granted_group_ids': [Command.set(to_add.ids)],
                'status': 'running',
                'activated_on': fields.Datetime.now(),
                'deactivated_on': False,
            })
            delegation._sk_take_snapshot('activate', team, to_add, groups_before)
            delegation._sk_add_approval_todos(team)
            delegation.message_post(body=Markup(self.env._(
                "Delegation activated: <b>%(count)s</b> team member(s) linked, <b>%(groups)s</b> group(s) added.",
                count=len(team), groups=len(to_add))))
            delegation._sk_notify('sk_manager_delegation.sk_mail_delegation_started')

    def _sk_deactivate(self, final_status):
        for delegation in self:
            if delegation.status != 'running':
                continue
            user = delegation.acting_user_id.sudo()
            groups_before = user.group_ids
            others = self.sudo().search([
                ('id', '!=', delegation.id),
                ('status', '=', 'running'),
                ('acting_user_id', '=', user.id),
            ])
            still_needed = others.required_group_ids
            to_remove = delegation.granted_group_ids - still_needed
            # groups another running delegation still needs: hand the clean-up over to it
            for group in delegation.granted_group_ids & still_needed:
                heir = others.filtered(lambda d: group in d.required_group_ids)[:1]
                heir.sudo().write({'granted_group_ids': [Command.link(group.id)]})
            if to_remove and user:
                user.write({'group_ids': [Command.unlink(g.id) for g in to_remove]})
            team = delegation.team_employee_ids
            delegation._sk_remove_approval_todos(team)
            delegation.sudo().write({
                'team_employee_ids': [Command.clear()],
                'granted_group_ids': [Command.clear()],
                'required_group_ids': [Command.clear()],
                'status': final_status,
                'deactivated_on': fields.Datetime.now(),
            })
            delegation._sk_take_snapshot('deactivate', team, to_remove, groups_before)
            delegation.message_post(body=Markup(self.env._(
                "Delegation deactivated: <b>%(count)s</b> team member(s) unlinked, <b>%(groups)s</b> group(s) removed.",
                count=len(team), groups=len(to_remove))))
            if final_status in ('finished', 'cancelled'):
                delegation._sk_notify('sk_manager_delegation.sk_mail_delegation_ended')

    def write(self, vals):
        restart = self.browse()
        if RESTART_FIELDS & set(vals):
            restart = self.filtered(lambda d: d.status == 'running')
            restart._sk_deactivate('waiting')
        result = super().write(vals)
        restart._sk_activate()
        return result

    def _sk_activate_if_due(self):
        today = fields.Date.context_today(self)
        self.filtered(lambda d: d.status == 'waiting' and d.start_date <= today <= d.end_date)._sk_activate()

    # ------------------------------------------------------------------
    # Buttons
    # ------------------------------------------------------------------
    def button_start(self):
        self._sk_activate()

    def button_stop(self):
        self._sk_deactivate('finished')

    def button_abort(self):
        running = self.filtered(lambda d: d.status == 'running')
        running._sk_deactivate('cancelled')
        (self - running).filtered(lambda d: d.status == 'waiting').write({'status': 'cancelled'})

    def button_reset_to_pending(self):
        self.filtered(lambda d: d.status == 'cancelled').write({'status': 'waiting'})

    def action_view_snapshots(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Access Snapshots'),
            'res_model': 'sk.delegation.snapshot',
            'view_mode': 'list,form',
            'domain': [('delegation_id', '=', self.id)],
            'context': {'create': False},
        }

    # ------------------------------------------------------------------
    # Scheduler
    # ------------------------------------------------------------------
    @api.model
    def _sk_cron_refresh_status(self):
        today = fields.Date.context_today(self)
        jobs = [(d, 'finished') for d in self.search([('status', '=', 'running'), ('end_date', '<', today)])]
        jobs += [(d, 'waiting') for d in self.search([('status', '=', 'running'), ('start_date', '>', today)])]
        jobs += [(d, None) for d in self.search(
            [('status', '=', 'waiting'), ('start_date', '<=', today), ('end_date', '>=', today)])]
        for delegation, final_status in jobs:
            try:
                with self.env.cr.savepoint():
                    if final_status:
                        delegation._sk_deactivate(final_status)
                    else:
                        delegation._sk_activate()
            except Exception:  # noqa: BLE001 - one bad record must not block the others
                _logger.exception("Delegation %s: scheduled status update failed", delegation.id)
