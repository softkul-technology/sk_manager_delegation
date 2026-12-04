# Part of Manager Delegation. License LGPL-3.
from odoo import models


class SkDelegationMixin(models.AbstractModel):
    """Inherit on any model whose records belong to an employee and whose
    manager rights should follow an active delegation.

    Set ``_sk_delegation_employee_field`` if the employee field is not
    ``employee_id``. The model also needs a matching ``sk.delegation.scope``
    record and an ``ir.rule`` on ``group_sk_acting_manager`` (see README).
    """
    _name = 'sk.delegation.mixin'
    _description = 'Delegation-aware Records'

    _sk_delegation_employee_field = 'employee_id'

    def _sk_delegated_team(self, user=None):
        """Employees the user currently manages on behalf of someone else, for this model."""
        user = user or self.env.user
        return self.env['sk.manager.delegation']._sk_team_of_acting_user(user, self._name)

    def _sk_acting_records(self, user=None):
        """Subset of ``self`` the user handles as acting manager."""
        team = self._sk_delegated_team(user)
        if not team:
            return self.browse()
        field = self._sk_delegation_employee_field
        return self.filtered(lambda rec: rec.sudo()[field] in team)

    def _sk_acting_users(self):
        """Acting managers currently covering the employee of this record."""
        self.ensure_one()
        employee = self.sudo()[self._sk_delegation_employee_field]
        return self.env['sk.manager.delegation']._sk_acting_users_of_employee(employee, self._name)
