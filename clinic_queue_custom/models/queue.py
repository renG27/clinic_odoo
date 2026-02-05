# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError

STATUS = [
    ("registered", "Registered"),
    ("arrived", "Arrived (Checked-in)"),
    ("ready", "Ready"),
    ("called", "Called"),
    ("in_room", "In Room"),
    ("on_hold", "On Hold"),
    ("done", "Done"),
    ("skipped", "Skipped"),
    ("canceled", "Canceled"),
]

FINAL_STATUSES = {"done", "skipped", "canceled"}

class ClinicQueue(models.Model):
    _name = "clinic.queue"
    _description = "Clinic Queue (Daily)"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, queue_number asc"

    clinic_id = fields.Many2one("clinic.clinic", required=True, index=True, tracking=True)
    date = fields.Date(required=True, index=True, default=fields.Date.context_today, tracking=True)
    queue_number = fields.Integer(required=True, index=True, tracking=True)

    patient_id = fields.Many2one("clinic.patient", required=True, ondelete="restrict", index=True, tracking=True)
    room_id = fields.Many2one("clinic.room", ondelete="set null", index=True, tracking=True)
    doctor_id = fields.Many2one("clinic.doctor", ondelete="set null", index=True, tracking=True)

    status = fields.Selection(STATUS, default="registered", required=True, index=True, tracking=True)

    registered_time = fields.Datetime(default=fields.Datetime.now, readonly=True)
    arrived_time = fields.Datetime(readonly=True)
    called_time = fields.Datetime(readonly=True)
    in_room_time = fields.Datetime(readonly=True)
    done_time = fields.Datetime(readonly=True)

    audit_note = fields.Char(help="Last critical action reason/note.")

    display_number = fields.Char(compute="_compute_display_number", store=True)

    _sql_constraints = [
        ("uniq_queue_per_day", "unique(clinic_id, date, queue_number)", "Queue number must be unique per clinic per day.")
    ]

    @api.depends("clinic_id", "date", "queue_number")
    def _compute_display_number(self):
        for q in self:
            if q.date and q.queue_number:
                q.display_number = f"{q.date.strftime('%Y%m%d')}-{q.queue_number:03d}"
            else:
                q.display_number = ""

    def _ensure_open_for_create(self, clinic, date):
        oh = self.env["clinic.operating.hour"]
        if not oh.is_open_now(clinic):
            raise UserError(_("Clinic is closed right now. Queue creation is blocked."))

        today = fields.Date.context_today(self)
        if date != today:
            raise UserError(_("Queue can only be created for today."))

    @api.model
    def _next_queue_number(self, clinic_id, date):
        self.env.cr.execute(
            "SELECT queue_number FROM clinic_queue WHERE clinic_id=%s AND date=%s ORDER BY queue_number DESC LIMIT 1 FOR UPDATE",
            (clinic_id, date)
        )
        row = self.env.cr.fetchone()
        return (row[0] if row else 0) + 1

    @api.model_create_multi
    def create(self, vals_list):
        records = self.browse()
        for vals in vals_list:
            clinic = self.env["clinic.clinic"].browse(vals.get("clinic_id"))
            if not clinic:
                raise ValidationError(_("Clinic is required."))
            patient = self.env["clinic.patient"].browse(vals.get("patient_id"))
            if not patient or not patient.date_of_birth:
                raise UserError(_("Patient must have a valid DOB (Module 1 rule)."))
            if getattr(patient.user_id, "x_platform_status", "active") == "disabled":
                raise UserError(_("User account is disabled."))

            date = vals.get("date") or fields.Date.context_today(self)
            if isinstance(date, str):
                date = fields.Date.from_string(date)

            self._ensure_open_for_create(clinic, date)

            if not vals.get("queue_number"):
                vals["queue_number"] = self._next_queue_number(clinic.id, date)

            vals.setdefault("status", "registered")

        records = super().create(vals_list)

        for q in records:
            self.env["clinic.queue.event"].create({
                "clinic_id": q.clinic_id.id,
                "queue_id": q.id,
                "event_type": "queue_created",
                "payload": {"queue_number": q.queue_number, "patient_id": q.patient_id.id},
            })
            self.env["clinic.audit.log"].log(
                event="queue.created",
                model="clinic.queue",
                res_id=q.id,
                clinic_id=q.clinic_id.id,
                reason="Queue created",
                new_value={"status": q.status, "queue_number": q.queue_number},
                metadata={"patient_id": q.patient_id.id},
            )
        return records

    def _require_not_final(self):
        for q in self:
            if q.status in FINAL_STATUSES:
                raise UserError(_("This queue is finalized and cannot be changed."))

    def action_check_in(self):
        self.ensure_one()
        self._require_not_final()
        today = fields.Date.context_today(self)
        if self.date != today:
            raise UserError(_("Check-in is only allowed on the queue day."))
        if self.status != "registered":
            raise UserError(_("Only registered queues can be checked-in."))
        self.write({"status": "arrived", "arrived_time": fields.Datetime.now()})
        self.env["clinic.queue.event"].create({"clinic_id": self.clinic_id.id, "queue_id": self.id, "event_type": "queue_checked_in", "payload": {}})
        self.env["clinic.audit.log"].log(event="queue.checked_in", model="clinic.queue", res_id=self.id, clinic_id=self.clinic_id.id,
                                         reason="Check-in", new_value={"status": "arrived"})

    def action_mark_ready(self):
        self.ensure_one()
        self._require_not_final()
        if self.status != "arrived":
            raise UserError(_("Only arrived queues can be marked ready."))
        self.write({"status": "ready"})
        self.env["clinic.queue.event"].create({"clinic_id": self.clinic_id.id, "queue_id": self.id, "event_type": "queue_ready", "payload": {}})
        self.env["clinic.audit.log"].log(event="queue.ready", model="clinic.queue", res_id=self.id, clinic_id=self.clinic_id.id,
                                         reason="Marked ready", new_value={"status": "ready"})

    def action_in_room(self):
        self.ensure_one()
        self._require_not_final()
        if self.status != "called":
            raise UserError(_("Only called queues can move to in-room."))
        if not self.room_id:
            raise UserError(_("Room must be assigned first."))
        self.write({"status": "in_room", "in_room_time": fields.Datetime.now()})
        self.room_id.write({"status": "occupied", "active_queue_id": self.id})
        self.env["clinic.queue.event"].create({"clinic_id": self.clinic_id.id, "queue_id": self.id, "event_type": "queue_in_room", "payload": {"room_id": self.room_id.id}})
        self.env["clinic.audit.log"].log(event="queue.in_room", model="clinic.queue", res_id=self.id, clinic_id=self.clinic_id.id,
                                         reason="Entered room", new_value={"status": "in_room"}, metadata={"room_id": self.room_id.id})

    def action_done(self):
        self.ensure_one()
        self._require_not_final()
        if self.status != "in_room":
            raise UserError(_("Only in-room queues can be completed."))
        self.write({"status": "done", "done_time": fields.Datetime.now()})
        if self.room_id:
            self.room_id.write({"status": "available", "active_queue_id": False})
        self.env["clinic.queue.event"].create({"clinic_id": self.clinic_id.id, "queue_id": self.id, "event_type": "queue_done", "payload": {}})
        self.env["clinic.audit.log"].log(event="queue.done", model="clinic.queue", res_id=self.id, clinic_id=self.clinic_id.id,
                                         reason="Done", new_value={"status": "done"})

    def action_on_hold(self, reason=None):
        self.ensure_one()
        self._require_not_final()
        if self.status not in ("called", "in_room"):
            raise UserError(_("Only called or in-room queues can be held."))
        old_room = self.room_id
        vals = {"status": "on_hold", "audit_note": reason or ""}
        if old_room:
            old_room.write({"status": "available", "active_queue_id": False})
            vals["room_id"] = False
        self.write(vals)
        self.env["clinic.queue.event"].create({"clinic_id": self.clinic_id.id, "queue_id": self.id, "event_type": "queue_on_hold", "payload": {"reason": reason or ""}})
        self.env["clinic.audit.log"].log(event="queue.on_hold", model="clinic.queue", res_id=self.id, clinic_id=self.clinic_id.id,
                                         reason=reason or "Hold", old_value={"room_id": old_room.id if old_room else False}, new_value={"status": "on_hold", "room_id": False})

    def action_skip(self, reason=None):
        self.ensure_one()
        self._require_not_final()
        if self.room_id:
            self.room_id.write({"status": "available", "active_queue_id": False})
        self.write({"status": "skipped", "audit_note": reason or ""})
        self.env["clinic.queue.event"].create({"clinic_id": self.clinic_id.id, "queue_id": self.id, "event_type": "queue_skipped", "payload": {"reason": reason or ""}})
        self.env["clinic.audit.log"].log(event="queue.skipped", model="clinic.queue", res_id=self.id, clinic_id=self.clinic_id.id,
                                         reason=reason or "Skip", new_value={"status": "skipped"})

    def action_cancel(self, reason=None):
        self.ensure_one()
        self._require_not_final()
        if self.room_id:
            self.room_id.write({"status": "available", "active_queue_id": False})
        self.write({"status": "canceled", "audit_note": reason or ""})
        self.env["clinic.queue.event"].create({"clinic_id": self.clinic_id.id, "queue_id": self.id, "event_type": "queue_canceled", "payload": {"reason": reason or ""}})
        self.env["clinic.audit.log"].log(event="queue.canceled", model="clinic.queue", res_id=self.id, clinic_id=self.clinic_id.id,
                                         reason=reason or "Cancel", new_value={"status": "canceled"})
