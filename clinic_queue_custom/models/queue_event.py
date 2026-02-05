# -*- coding: utf-8 -*-
from odoo import fields, models

class ClinicQueueEvent(models.Model):
    _name = "clinic.queue.event"
    _description = "Queue Event (Integration Feed)"
    _order = "create_date desc"

    clinic_id = fields.Many2one("clinic.clinic", required=True, index=True)
    queue_id = fields.Many2one("clinic.queue", required=True, ondelete="cascade", index=True)
    event_type = fields.Selection([
        ("queue_created", "Queue Created"),
        ("queue_checked_in", "Queue Checked-In"),
        ("queue_ready", "Queue Ready"),
        ("queue_called", "Queue Called"),
        ("queue_in_room", "Queue In Room"),
        ("queue_done", "Queue Done"),
        ("queue_on_hold", "Queue On Hold"),
        ("queue_skipped", "Queue Skipped"),
        ("queue_canceled", "Queue Canceled"),
    ], required=True, index=True)
    payload = fields.Json(default=dict)
