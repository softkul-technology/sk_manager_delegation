# Part of Manager Delegation. License LGPL-3.
from odoo import fields, models


class SkDelegationScope(models.Model):
    """An application (model) whose manager rights can be delegated.

    The module ships with one scope, *Time Off Requests* (hr.leave). To make
    another model delegable, see README.rst > "Adding another model".
    """
    _name = 'sk.delegation.scope'
    _description = 'Delegation Scope'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    model_id = fields.Many2one('ir.model', string='Model', required=True, ondelete='cascade')
    model = fields.Char(related='model_id.model', store=True, string='Model Name')
    description = fields.Text()

    _model_unique = models.Constraint('UNIQUE(model_id)', 'A model can only have one delegation scope.')
