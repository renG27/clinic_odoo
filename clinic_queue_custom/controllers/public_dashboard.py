# -*- coding: utf-8 -*-
from odoo import http, fields
from odoo.http import request

class ClinicPublicDashboard(http.Controller):

    @http.route(['/clinic/<int:clinic_id>/dashboard'], type='http', auth='public', website=True)
    def clinic_dashboard_selector(self, clinic_id, **kw):
        clinic = request.env['clinic.clinic'].sudo().browse(clinic_id)
        if not clinic:
            return request.not_found()
        rooms = request.env['clinic.room'].sudo().search([('clinic_id','=',clinic.id),('status','!=','disabled')], order="room_code asc")
        return request.render('clinic_queue_custom.public_dashboard_selector', {"clinic": clinic, "rooms": rooms})

    @http.route(['/clinic/<int:clinic_id>/room/<int:room_id>/dashboard'], type='http', auth='public', website=True)
    def dashboard(self, clinic_id, room_id, **kw):
        clinic = request.env['clinic.clinic'].sudo().browse(clinic_id)
        room = request.env['clinic.room'].sudo().browse(room_id)
        if not clinic or not room or room.clinic_id.id != clinic.id:
            return request.not_found()
        return request.render('clinic_queue_custom.public_dashboard_page', {"clinic": clinic, "room": room})

    @http.route(['/clinic/<int:clinic_id>/room/<int:room_id>/dashboard_data'], type='http', auth='public', methods=['GET'], csrf=False)
    def dashboard_data(self, clinic_id, room_id, **kw):
        clinic = request.env['clinic.clinic'].sudo().browse(clinic_id)
        room = request.env['clinic.room'].sudo().browse(room_id)
        if not clinic or not room or room.clinic_id.id != clinic.id:
            return request.make_json_response({"error": "not_found"}, status=404)

        today = fields.Date.context_today(request.env['clinic.queue'].sudo())
        Queue = request.env['clinic.queue'].sudo()

        active = Queue.search([
            ('clinic_id','=',clinic.id),
            ('date','=',today),
            ('room_id','=',room.id),
            ('status','in',('called','in_room')),
        ], order="called_time desc, queue_number asc", limit=1)

        next_q = Queue.search([
            ('clinic_id','=',clinic.id),
            ('date','=',today),
            ('status','in',('ready','arrived')),
            ('id','!=', active.id if active else 0),
        ], order="status desc, queue_number asc", limit=3)

        return request.make_json_response({
            "clinic": clinic.name,
            "room": room.room_code,
            "active_number": active.queue_number if active else None,
            "next_numbers": [q.queue_number for q in next_q],
            "speak_text": f"Nomor antrian {active.queue_number}, silakan menuju ruang {room.room_code}." if active else "",
        })
