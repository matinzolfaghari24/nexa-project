(function () {
    const panel = document.querySelector('[data-otp]');
    if (!panel) return;
    const phoneForm = panel.querySelector('[data-otp-phone]');
    const codeArea = panel.querySelector('[data-otp-code-area]');
    const codeForm = panel.querySelector('[data-otp-code]');
    const resend = panel.querySelector('[data-otp-resend]');
    const change = panel.querySelector('[data-otp-change]');
    const message = panel.querySelector('[data-otp-message]');
    const token = panel.querySelector('[name=csrfmiddlewaretoken]').value;
    let state, receivedAt, busy = false, retryUntil = 0;

    function update(data) {
        if (data.server_now) {
            state = data;
            receivedAt = performance.now();
            phoneForm.hidden = data.stage !== 'phone';
            codeArea.hidden = data.stage !== 'code';
            panel.querySelector('[data-otp-number]').textContent = data.phone;
        }
        if (data.retry_after) retryUntil = performance.now() + data.retry_after * 1000;
        tick();
    }
    function tick() {
        if (!state) return;
        const now = state.server_now + performance.now() - receivedAt;
        const wait = Math.max(0, Math.ceil(((state.resend_at || 0) - now) / 1000), Math.ceil((retryUntil - performance.now()) / 1000));
        const remaining = Math.max(0, Math.ceil(((state.expires_at || 0) - now) / 1000));
        resend.textContent = wait ? 'ارسال مجدد تا ' + wait.toLocaleString('fa-IR') + ' ثانیه' : 'ارسال مجدد کد';
        resend.disabled = busy || wait > 0;
        codeForm.querySelector('button').disabled = busy || !state.usable || remaining === 0;
        panel.querySelector('[data-otp-expiry]').textContent = state.usable && remaining
            ? 'اعتبار کد: ' + remaining.toLocaleString('fa-IR') + ' ثانیه'
            : 'کد قابل استفاده نیست؛ کد جدید درخواست کنید.';
        phoneForm.querySelector('button').disabled = busy || (state.stage === 'phone' && wait > 0);
        change.disabled = busy;
    }
    async function request(url, data) {
        if (busy) return;
        busy = true;
        message.textContent = 'در حال بررسی…';
        tick();
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 20000);
        try {
            const response = await fetch(url, { method: 'POST', body: data, credentials: 'same-origin', signal: controller.signal,
                headers: { 'X-CSRFToken': token, 'X-Requested-With': 'XMLHttpRequest' } });
            if (response.status === 403) throw new Error('درخواست تأیید نشد؛ صفحه را تازه کنید.');
            const result = await response.json();
            update(result);
            message.textContent = result.error || Object.values(result.errors || {}).flat().map(error => error.message).join(' ') || result.message || '';
            if (result.redirect) { window.location.assign(result.redirect); return; }
            if (response.ok) {
                codeForm.reset();
                if (result.stage === 'code') codeForm.querySelector('[name=code]').focus({ preventScroll: true });
                if (result.stage === 'phone') phoneForm.querySelector('input[name=phone]').focus({ preventScroll: true });
            }
        } catch (error) {
            message.textContent = ['TypeError', 'AbortError'].includes(error.name) ? 'ارتباط برقرار نشد؛ وضعیت را بررسی و دوباره تلاش کنید.' : error.message;
            await sync();
        } finally { clearTimeout(timeout); busy = false; tick(); }
    }
    async function sync() {
        try {
            const response = await fetch(panel.dataset.status, { credentials: 'same-origin', cache: 'no-store' });
            if (response.ok) update(await response.json());
        } catch (_) {}
    }
    phoneForm.addEventListener('submit', event => { event.preventDefault(); request(panel.dataset.send, new FormData(phoneForm)); });
    codeForm.addEventListener('submit', event => { event.preventDefault(); request(panel.dataset.verify, new FormData(codeForm)); });
    resend.addEventListener('click', () => { const data = new FormData(); data.set('resend', '1'); request(panel.dataset.send, data); });
    change.addEventListener('click', () => request(panel.dataset.change, new FormData()));
    update(JSON.parse(document.getElementById('otp-initial-state').textContent));
    setInterval(tick, 250);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) sync(); });
    sync();
})();
