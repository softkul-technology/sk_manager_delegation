# Part of Manager Delegation. License LGPL-3.
from . import models


def sk_end_running_delegations(env):
    """Before uninstalling, end running delegations so the groups they added are taken back."""
    running = env['sk.manager.delegation'].sudo().search([('status', '=', 'running')])
    running._sk_deactivate('cancelled')
