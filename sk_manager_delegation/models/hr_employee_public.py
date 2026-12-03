# Part of SK Manager Delegation. License LGPL-3.
from odoo import fields, models


class HrEmployeePublic(models.Model):
    _inherit = 'hr.employee.public'

    # Non-HR users search employees through this SQL view, so the field used
    # in record rules / employee domains must be reachable here as well.
    sk_acting_user_ids = fields.Many2many(
        'res.users', string='Delegatee Users',
        compute='_compute_sk_acting_user_ids', search='_search_sk_acting_user_ids')

    def _compute_sk_acting_user_ids(self):
        self._compute_from_employee('sk_acting_user_ids')

    def _search_sk_acting_user_ids(self, operator, value):
        employee_ids = self.env['hr.employee'].sudo()._search([('sk_acting_user_ids', operator, value)])
        return [('id', 'in', employee_ids)]
