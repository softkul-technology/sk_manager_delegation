=====================
SK Manager Delegation
=====================

.. image:: static/description/banner.png
   :alt: SK Manager Delegation

Lets a line manager hand over their duties to a colleague (the *acting
manager*) while they are on time off. Built for **Odoo 19**.

Features
========

* **Delegate Employee** field on time off requests.
* A delegation with the same dates is created when the time off is approved.
* A daily scheduled action activates delegations on the start date and
  closes them after the end date.
* While active, the acting manager can see and handle the time off and
  allocations of the absent manager's direct reports and coachees.
* Optional temporary sharing of role groups (when ``res.users.res_user_access``
  from a user-role module such as ``insys_user_access`` is available).
* E-mail to the acting manager when a delegation starts and ends.
* Cancelling the time off cancels the delegation and removes access at once.
* The manager / coach hierarchy is never modified.

Delegation states
=================

=========  ==============================================================
Pending    Created, waiting for the start date (or manual activation).
Active     Team linked, groups shared, acting manager has access.
Done       Period over; links and groups removed.
Cancelled  Stopped by the user or because the time off was cancelled.
=========  ==============================================================

Usage
=====

1. Create a time off request and set **Delegate Employee**.
2. Approve the request; a *Pending* delegation appears under
   **Employees > Delegations > Manager Delegations**.
3. The scheduled action *Manager Delegation: start / end by date* does the
   rest. HR officers can also use **Activate**, **End Delegation** and
   **Cancel** on the delegation form.

Installation
============

1. Copy ``sk_manager_delegation`` into your addons path.
2. Update the apps list and install **SK Manager Delegation**.
3. If you use a user-role module that provides ``res_user_access``, make sure
   the approver roles include the *Time Off Responsible* group.

Dependencies: ``mail``, ``hr``, ``hr_holidays``.

Technical notes
===============

* Model: ``sk.manager.delegation``.
* New fields: ``hr.employee.sk_delegation_ids``, ``hr.employee.sk_acting_user_ids``
  (also searchable on ``hr.employee.public``), ``hr.leave.sk_acting_employee_id``.
* Extended record rules (defaults restored on uninstall):
  ``hr_leave_rule_responsible_read``, ``hr_leave_rule_responsible_update``,
  ``hr_leave_rule_officer_update``, ``hr_leave_rule_employee_update``,
  ``hr_leave_allocation_rule_employee``, ``hr_leave_allocation_rule_employee_update``.
  Domains live in ``models/leave_rule_domains.py``.

Credits
=======

Author: Salman Malik <salmanmalik9475@gmail.com>

License: LGPL-3
