# -*- coding: utf-8 -*-
from odoo import fields, models

class ClinicQueueHoldWizard(models.TransientModel):
    _name = "clinic.queue.hold.wizard"
    _description = "Hold Queue Wizard"

    queue_id = fields.Many2one("clinic.queue", required=True)
    reason = fields.Char()

    def action_hold(self):
        self.ensure_one()
        self.queue_id.action_on_hold(reason=self.reason)
        return {"type": "ir.actions.act_window_close"}
