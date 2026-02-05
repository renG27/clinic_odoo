# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError

class ClinicQueueCallWizard(models.TransientModel):
    _name = "clinic.queue.call.wizard"
    _description = "Call Queue Wizard"

    queue_id = fields.Many2one("clinic.queue", required=True)
    room_id = fields.Many2one("clinic.room", required=True, domain="[('clinic_id','=',clinic_id),('status','!=','disabled')]")
    doctor_id = fields.Many2one("clinic.doctor", domain="[('clinic_id','=',clinic_id),('status','=','active')]")
    clinic_id = fields.Many2one("clinic.clinic", related="queue_id.clinic_id", store=False)
    override_doctor = fields.Boolean(default=False)
    note = fields.Char(string="Note (Audit)")

    @api.onchange("room_id")
    def _onchange_room(self):
        if self.room_id and self.room_id.default_doctor_id and not self.override_doctor:
            self.doctor_id = self.room_id.default_doctor_id

    def action_call(self):
        self.ensure_one()
        q = self.queue_id
        if q.status not in ("arrived", "ready"):
            raise UserError(_("Queue must be checked-in (Arrived/Ready) before calling."))
        room = self.room_id
        if room.status == "disabled":
            raise UserError(_("Room is disabled."))
        if room.active_queue_id:
            raise UserError(_("Room is occupied by another active queue."))

        q.write({
            "room_id": room.id,
            "doctor_id": self.doctor_id.id if self.doctor_id else False,
            "status": "called",
            "called_time": fields.Datetime.now(),
            "audit_note": self.note or "",
        })
        room.write({"status": "occupied", "active_queue_id": q.id})

        self.env["clinic.queue.event"].create({
            "clinic_id": q.clinic_id.id,
            "queue_id": q.id,
            "event_type": "queue_called",
            "payload": {"room_id": room.id, "doctor_id": self.doctor_id.id if self.doctor_id else False, "manual_call": True, "mode": "wizard"},
        })
        self.env["clinic.audit.log"].log(
            event="queue.called",
            model="clinic.queue",
            res_id=q.id,
            clinic_id=q.clinic_id.id,
            reason=self.note or "Manual call (wizard)",
            new_value={"status": "called", "room_id": room.id, "doctor_id": self.doctor_id.id if self.doctor_id else False},
            metadata={"manual_call": True, "mode": "wizard"},
        )
        return {"type": "ir.actions.act_window_close"}
