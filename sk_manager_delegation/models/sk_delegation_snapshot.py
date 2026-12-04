# Part of Manager Delegation. License LGPL-3.
from odoo import api, fields, models


class SkDelegationSnapshot(models.Model):
    """Read-only record of the delegatee's access around each change."""
    _name = 'sk.delegation.snapshot'
    _description = 'Delegation Access Snapshot'
    _order = 'taken_on desc, id desc'
    _rec_name = 'event'

    delegation_id = fields.Many2one('sk.manager.delegation', required=True, ondelete='cascade', index=True)
    event = fields.Selection(
        [('activate', 'Activated'), ('deactivate', 'Deactivated')], required=True, readonly=True)
    taken_on = fields.Datetime(string='Date', default=fields.Datetime.now, required=True, readonly=True)
    done_by_id = fields.Many2one('res.users', string='Done By', default=lambda self: self.env.user, readonly=True)
    user_id = fields.Many2one('res.users', string='Delegatee User', readonly=True)
    team_employee_ids = fields.Many2many(
        'hr.employee', 'sk_snapshot_employee_rel', 'snapshot_id', 'employee_id',
        string='Team', readonly=True,
        help='Employees linked (on activation) or unlinked (on deactivation).')
    groups_before_ids = fields.Many2many(
        'res.groups', 'sk_snapshot_group_before_rel', 'snapshot_id', 'group_id',
        string='Groups Before', readonly=True)
    groups_changed_ids = fields.Many2many(
        'res.groups', 'sk_snapshot_group_changed_rel', 'snapshot_id', 'group_id',
        string='Groups Added / Removed', readonly=True)
    groups_after_ids = fields.Many2many(
        'res.groups', 'sk_snapshot_group_after_rel', 'snapshot_id', 'group_id',
        string='Groups After', readonly=True)
    summary = fields.Char(compute='_compute_summary')

    @api.depends('event', 'team_employee_ids', 'groups_changed_ids')
    def _compute_summary(self):
        for snap in self:
            verb = self.env._('added') if snap.event == 'activate' else self.env._('removed')
            snap.summary = self.env._(
                "%(team)s team member(s), %(groups)s group(s) %(verb)s",
                team=len(snap.team_employee_ids), groups=len(snap.groups_changed_ids), verb=verb)
