odoo.define('clinic_queue_custom.public_dashboard', function (require) {
  'use strict';
  const publicWidget = require('web.public.widget');

  publicWidget.registry.ClinicPublicDashboard = publicWidget.Widget.extend({
    selector: '.o_clinic_public_dashboard',
    start: function () {
      this.lastActive = null;
      this.poll();
      this._interval = setInterval(this.poll.bind(this), 1500);
      return this._super.apply(this, arguments);
    },
    destroy: function () {
      if (this._interval) clearInterval(this._interval);
      return this._super.apply(this, arguments);
    },
    poll: async function () {
      const clinicId = this.el.dataset.clinicId;
      const roomId = this.el.dataset.roomId;
      try {
        const res = await fetch(`/clinic/${clinicId}/room/${roomId}/dashboard_data`, { credentials: 'same-origin' });
        const data = await res.json();

        const activeEl = this.el.querySelector('[data-role="active-number"]');
        const nextEl = this.el.querySelector('[data-role="next-list"]');

        if (activeEl) activeEl.textContent = data.active_number || '-';
        if (nextEl) {
          nextEl.innerHTML = '';
          (data.next_numbers || []).forEach((n) => {
            const li = document.createElement('li');
            li.textContent = n;
            nextEl.appendChild(li);
          });
        }

        if (data.active_number && this.lastActive !== data.active_number) {
          this.lastActive = data.active_number;
          if (data.speak_text) {
            try {
              const u = new SpeechSynthesisUtterance(data.speak_text);
              window.speechSynthesis.cancel();
              window.speechSynthesis.speak(u);
            } catch (e) {}
          }
        }
      } catch (e) {}
    },
  });
});
