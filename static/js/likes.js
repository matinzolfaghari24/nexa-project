// ارسال فرم لایک بدون رفرش یا تغییر آدرس صفحه.
document.addEventListener('submit', async function (event) {
    const form = event.target;
    if (!form.matches('.like-form')) return;
    event.preventDefault();

    const button = form.querySelector('button');
    if (button.disabled) return;
    const widget = form.closest('.like-widget');
    const error = widget.querySelector('.like-error');
    button.disabled = true;
    error.hidden = true;

    try {
        const response = await fetch(form.action, {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
            body: new FormData(form), // شامل توکن CSRF فرم است.
        });
        if (response.status === 401) throw new Error('نشست ورود تمام شده است؛ لطفاً دوباره وارد شوید.');
        if (response.status === 403) throw new Error('درخواست تأیید نشد؛ صفحه را تازه کنید و دوباره تلاش کنید.');
        if (!response.ok) throw new Error('ثبت پسندیدن انجام نشد؛ دوباره تلاش کنید.');
        const data = await response.json();

        // وضعیت را فقط بعد از پاسخ موفق سرور تغییر می‌دهیم.
        widget.querySelector('.like-count').textContent = 'تعداد لایک: ' + data.count;
        button.textContent = data.liked ? '♥ لغو پسندیدن' : '♡ پسندیدن';
        button.setAttribute('aria-pressed', String(data.liked));
        form.action = data.liked ? form.dataset.unlikeUrl : form.dataset.likeUrl;

        const favorites = form.closest('[data-favorites]');
        if (favorites && !data.liked) {
            form.closest('.product-card').remove();
            if (!favorites.querySelector('.product-card')) {
                const empty = document.createElement('p');
                empty.textContent = 'هنوز محصولی را نپسندیده‌اید.';
                favorites.appendChild(empty);
            }
        }
    } catch (exception) {
        error.textContent = exception instanceof TypeError
            ? 'ارتباط با سرور برقرار نشد؛ دوباره تلاش کنید.' : exception.message;
        error.hidden = false;
    } finally {
        button.disabled = false;
    }
});
