==================
Manager Delegation
==================

.. image:: static/description/banner.png
   :alt: Manager Delegation

While a manager is away, a colleague (the *delegatee*) takes over their
manager rights for a period. Built for **Odoo 19**.

How it works
============

* **Who is covered:** the delegator's direct reports (employees whose
  *Manager* field is the delegator). The delegatee is never part of their own
  delegated team.
* **What the delegatee gets** (scope *Time Off Requests*): see, approve,
  refuse and edit the team's time off requests exactly like the employees'
  time off manager, including two-step first approval, already-started time
  off, private reasons and the approval to-dos. Allocations are not included.
* **Shared, not transferred:** the delegator keeps all their own rights.
* **Additive record rule:** a new rule on ``hr.leave`` for the group
  *Acting Manager (Delegation)*. The standard ``hr_holidays`` rules are never
  modified.
* **Access snapshots:** every activation and deactivation records the team,
  the delegatee's groups before, the groups added or removed, and the groups
  after. Ending a delegation removes exactly what it added and nothing else.

Lifecycle
=========

=========  ==================================================================
Pending    Created by HR, or when a time off with a *Delegate Employee* is
           approved.
Active     Team linked, groups added, approval to-dos given, e-mail sent.
           Starts on the start date (hourly scheduled action), straight away
           when the approved time off already started, or with *Activate*.
Done       After the end date: team unlinked, added groups removed, to-dos
           removed, e-mail sent.
Cancelled  Cancelled by HR, or because the time off was refused, cancelled or
           sent back for approval. *Reset to Pending* reopens it.
=========  ==================================================================

Changing the delegatee, the delegator or the scopes of an active delegation
ends it and starts it again (two snapshots). Moving its dates into the future
puts it back to *Pending*.

Groups
======

While active, the delegatee receives:

* *Acting Manager (Delegation)*, which carries the record rule and the
  *Time Off > Delegated to Me* menu;
* if a user-role module provides ``res.users.res_user_access`` (for example
  ``insys_user_access``): the groups of the delegator's role that the
  delegatee's role lacks.

Groups that are or imply *Settings* / *Access Rights* administration are never
handed over. Groups the delegatee already had are not recorded as added, so
they stay after the delegation. When two delegations to the same user are
active, ending one keeps the groups the other still needs.

Usage
=====

* **Employees > Delegations > Manager Delegations**: create, activate, end or
  cancel delegations. Tabs show the team, the current access and the
  snapshots.
* **Employees > Delegations > Access Snapshots**: every access change.
* **Employees > Delegations > Delegation Scopes** (HR administrators): the
  applications that can be delegated.
* **Time Off > Delegated to Me**: the delegatee's list of the team's requests.
* On a time off request, set **Delegate Employee**; the **Delegation** button
  opens the linked delegation.

Access rights
=============

=========================  ================================================
Internal User              Read their own delegations (as delegator or
                           delegatee) and their snapshots
Employees / Officer        Create, activate, end and cancel all delegations
Employees / Administrator  Also manage delegation scopes
=========================  ================================================

Adding another model
====================

Example: let the delegatee approve the team's expenses.

1. Make the model delegation-aware::

       class HrExpense(models.Model):
           _name = 'hr.expense'
           _inherit = ['hr.expense', 'sk.delegation.mixin']
           # _sk_delegation_employee_field = 'employee_id'  (default)

   The mixin provides ``_sk_delegated_team()``, ``_sk_acting_records()`` and
   ``_sk_acting_users()``.

2. Add a scope record::

       <record id="sk_scope_expense" model="sk.delegation.scope">
           <field name="name">Expenses</field>
           <field name="model_id" ref="hr_expense.model_hr_expense"/>
       </record>

3. Add an additive rule on the carrier group::

       <record id="sk_rule_expense_acting_manager" model="ir.rule">
           <field name="name">Expenses: acting manager of a delegated team</field>
           <field name="model_id" ref="hr_expense.model_hr_expense"/>
           <field name="groups" eval="[Command.link(ref('sk_manager_delegation.group_sk_acting_manager'))]"/>
           <field name="domain_force">[('employee_id.sk_delegation_ids', 'any', [
               ('acting_user_id', '=', user.id),
               ('status', '=', 'running'),
               ('scope_ids.model', '=', 'hr.expense'),
           ])]</field>
       </record>

4. Where the model checks "is this user the employee's manager" in Python
   (approval buttons, state checks), also accept
   ``record in record._sk_acting_records()``.

Put this in a small bridge module (e.g. ``sk_manager_delegation_expense``)
depending on both modules.

Technical notes
===============

* Models: ``sk.manager.delegation``, ``sk.delegation.snapshot``,
  ``sk.delegation.scope``, mixin ``sk.delegation.mixin``.
* ``hr.leave`` hooks: ``_get_next_states_by_state``,
  ``_check_double_validation_rules``, ``write`` (time off already started),
  ``_compute_description`` / ``_inverse_description``,
  ``_get_responsible_for_approval``, ``_get_employee_domain``.
* Upgrading from 19.0.1.x restores the six ``hr_holidays`` rules that version
  rewrote, and records the groups of running delegations so they are removed
  when those delegations end.
* Uninstalling ends running delegations first, so their groups are taken back.

Credits
=======

Author: Softkul Technology <softkultechnology@gmail.com>

License: LGPL-3
