# -*- coding: utf-8 -*-
from odoo import http, fields
from odoo.http import request

class ClinicPortalQueue(http.Controller):

    @http.route(['/my/queue'], type='http', auth='user', website=True, methods=['GET'])
    def my_queue(self, **kw):
        user = request.env.user
        user._check_platform_active()

        today = fields.Date.context_today(request.env['clinic.queue'])
        Queue = request.env['clinic.queue'].sudo()
        Patient = request.env['clinic.patient'].sudo()

        selected_id = request.session.get("selected_patient_id")
        selected_patient = Patient.search([('id','=',selected_id),('user_id','=',user.id)], limit=1) if selected_id else False
        q = Queue.search([('patient_id','=',selected_patient.id),('date','=',today)], limit=1) if selected_patient else False
        clinics = request.env['clinic.clinic'].sudo().search([('status','=','active')])

        return request.render('clinic_queue_custom.portal_queue_page', {
            "selected_patient": selected_patient,
            "queue": q,
            "clinics": clinics,
        })

    @http.route(['/my/queue/take'], type='http', auth='user', website=True, methods=['POST'])
    def take_queue(self, **post):
        user = request.env.user
        user._check_platform_active()

        Patient = request.env['clinic.patient'].sudo()
        selected_id = request.session.get("selected_patient_id")
        patient = Patient.search([('id','=',selected_id),('user_id','=',user.id)], limit=1)
        if not patient:
            return request.redirect('/my/patients')

        clinic_id = int(post.get("clinic_id") or 0)
        clinic = request.env['clinic.clinic'].sudo().browse(clinic_id)
        if not clinic:
            return request.redirect('/my/queue')

        Queue = request.env['clinic.queue'].sudo()
        try:
            Queue.create({"clinic_id": clinic.id, "patient_id": patient.id, "date": fields.Date.context_today(Queue)})
        except Exception:
            pass
        return request.redirect('/my/queue')

    @http.route(['/my/queue/<int:queue_id>/checkin'], type='http', auth='user', website=True, methods=['POST'])
    def checkin(self, queue_id, **post):
        user = request.env.user
        user._check_platform_active()
        Queue = request.env['clinic.queue'].sudo()
        q = Queue.browse(queue_id)
        if not q or q.patient_id.user_id.id != user.id:
            return request.not_found()
        try:
            q.action_check_in()
        except Exception:
            pass
        return request.redirect('/my/queue')
