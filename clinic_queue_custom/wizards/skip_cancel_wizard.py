# -*- coding: utf-8 -*-
from odoo import fields, models

class ClinicQueueSkipCancelWizard(models.TransientModel):
    _name = "clinic.queue.skip.cancel.wizard"
    _description = "Skip/Cancel Queue Wizard"

    queue_id = fields.Many2one("clinic.queue", required=True)
    action_type = fields.Selection([("skip","Skip"),("cancel","Cancel")], required=True)
    reason = fields.Char(required=True)

    def action_apply(self):
        self.ensure_one()
        if self.action_type == "skip":
            self.queue_id.action_skip(reason=self.reason)
        else:
            self.queue_id.action_cancel(reason=self.reason)
        return {"type": "ir.actions.act_window_close"}
