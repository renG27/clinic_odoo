# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError

class ClinicRoom(models.Model):
    _inherit = "clinic.room"

    active_queue_id = fields.Many2one("clinic.queue", string="Active Queue", ondelete="set null", index=True, tracking=True)

    # Console-friendly computed fields (so kanban can render without opening queue record)
    active_queue_number = fields.Integer(compute="_compute_active_queue_meta", store=False)
    active_queue_status = fields.Selection([
        ("registered", "Registered"),
        ("arrived", "Arrived (Checked-in)"),
        ("ready", "Ready"),
        ("called", "Called"),
        ("in_room", "In Room"),
        ("on_hold", "On Hold"),
        ("done", "Done"),
        ("skipped", "Skipped"),
        ("canceled", "Canceled"),
    ], compute="_compute_active_queue_meta", store=False)

    next_ready_queue_id = fields.Many2one("clinic.queue", compute="_compute_next_ready_queue", string="Next (Ready)", store=False)
    next_arrived_queue_id = fields.Many2one("clinic.queue", compute="_compute_next_arrived_queue", string="Next (Arrived)", store=False)

    @api.depends("active_queue_id")
    def _compute_active_queue_meta(self):
        for room in self:
            room.active_queue_number = room.active_queue_id.queue_number if room.active_queue_id else 0
            room.active_queue_status = room.active_queue_id.status if room.active_queue_id else False

    @api.depends("clinic_id")
    def _compute_next_ready_queue(self):
        Queue = self.env["clinic.queue"]
        today = fields.Date.context_today(self)
        for room in self:
            if not room.clinic_id:
                room.next_ready_queue_id = False
                continue
            room.next_ready_queue_id = Queue.search([
                ("clinic_id","=",room.clinic_id.id),
                ("date","=",today),
                ("status","=","ready"),
            ], order="queue_number asc", limit=1)

    @api.depends("clinic_id")
    def _compute_next_arrived_queue(self):
        Queue = self.env["clinic.queue"]
        today = fields.Date.context_today(self)
        for room in self:
            if not room.clinic_id:
                room.next_arrived_queue_id = False
                continue
            room.next_arrived_queue_id = Queue.search([
                ("clinic_id","=",room.clinic_id.id),
                ("date","=",today),
                ("status","=","arrived"),
            ], order="queue_number asc", limit=1)

    # --- Single-screen operations ---
    def action_room_call_next_default(self):
        """One-tap call next: assigns room + default doctor (if any) and marks CALLED.
        Uses no wizard, for maximum operator speed. Audit note is empty (allowed)."""
        self.ensure_one()
        if self.status == "disabled":
            raise UserError(_("Room is disabled."))
        if self.active_queue_id:
            raise UserError(_("Room already has an active queue."))

        q = self.next_ready_queue_id or self.next_arrived_queue_id
        if not q:
            raise UserError(_("No ready/arrived queue available to call."))

        # checked-in rule already satisfied by arrived/ready
        if q.status not in ("arrived", "ready"):
            raise UserError(_("Queue must be arrived/ready before calling."))

        if self.active_queue_id:
            raise UserError(_("Room is occupied."))

        doctor = self.default_doctor_id
        q.write({
            "room_id": self.id,
            "doctor_id": doctor.id if doctor else False,
            "status": "called",
            "called_time": fields.Datetime.now(),
            "audit_note": "",
        })
        self.write({"status": "occupied", "active_queue_id": q.id})

        self.env["clinic.queue.event"].create({
            "clinic_id": q.clinic_id.id,
            "queue_id": q.id,
            "event_type": "queue_called",
            "payload": {"room_id": self.id, "doctor_id": doctor.id if doctor else False, "manual_call": True, "mode": "default"},
        })
        self.env["clinic.audit.log"].log(
            event="queue.called",
            model="clinic.queue",
            res_id=q.id,
            clinic_id=q.clinic_id.id,
            reason="Manual call (default)",
            new_value={"status": "called", "room_id": self.id, "doctor_id": doctor.id if doctor else False},
            metadata={"manual_call": True, "mode": "default"},
        )
        return True

    def action_room_call_next(self):
        """Call next but open wizard (for room/doctor override)."""
        self.ensure_one()
        if self.status == "disabled":
            raise UserError(_("Room is disabled."))
        if self.active_queue_id:
            raise UserError(_("Room already has an active queue."))

        q = self.next_ready_queue_id or self.next_arrived_queue_id
        if not q:
            raise UserError(_("No ready/arrived queue available to call."))
        action = self.env.ref("clinic_queue_custom.action_call_wizard").read()[0]
        action["context"] = {"default_queue_id": q.id, "default_room_id": self.id}
        return action

    def action_room_in_room_active(self):
        self.ensure_one()
        if not self.active_queue_id:
            raise UserError(_("No active queue in this room."))
        if self.active_queue_id.status != "called":
            raise UserError(_("Active queue must be in 'Called' status to move to 'In Room'."))
        self.active_queue_id.action_in_room()
        return True

    def action_room_done_active(self):
        self.ensure_one()
        if not self.active_queue_id:
            raise UserError(_("No active queue in this room."))
        if self.active_queue_id.status != "in_room":
            raise UserError(_("Active queue must be 'In Room' to mark done."))
        self.active_queue_id.action_done()
        return True

    def action_room_hold_active_quick(self):
        """Quick hold without reason (reason optional). Frees room immediately."""
        self.ensure_one()
        if not self.active_queue_id:
            raise UserError(_("No active queue in this room."))
        self.active_queue_id.action_on_hold(reason="")
        return True

    def action_room_hold_active(self):
        self.ensure_one()
        if not self.active_queue_id:
            raise UserError(_("No active queue in this room."))
        action = self.env.ref("clinic_queue_custom.action_hold_wizard").read()[0]
        action["context"] = {"default_queue_id": self.active_queue_id.id}
        return action

    def action_room_skip_active(self):
        self.ensure_one()
        if not self.active_queue_id:
            raise UserError(_("No active queue in this room."))
        action = self.env.ref("clinic_queue_custom.action_skip_cancel_wizard").read()[0]
        action["context"] = {"default_queue_id": self.active_queue_id.id, "default_action_type": "skip"}
        return action

    def action_room_cancel_active(self):
        self.ensure_one()
        if not self.active_queue_id:
            raise UserError(_("No active queue in this room."))
        action = self.env.ref("clinic_queue_custom.action_skip_cancel_wizard").read()[0]
        action["context"] = {"default_queue_id": self.active_queue_id.id, "default_action_type": "cancel"}
        return action
