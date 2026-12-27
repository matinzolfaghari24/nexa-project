(function () {
    const headers = { 'X-Requested-With': 'XMLHttpRequest' };
    const format = value => Number(value).toLocaleString('fa-IR');
    let stepBusy = false;
    let cartBusy = false;

    function deliveryFields() {
        const form = document.querySelector('[data-delivery-form]');
        if (!form) return;
        form.noValidate = true;
        const pickup = form.querySelector('[name=delivery_method]:checked')?.value === 'pickup';
        const fields = form.querySelector('[data-pickup-fields]');
        fields.hidden = !pickup;
        fields.querySelectorAll('input').forEach(input => {
            input.disabled = !pickup;
            input.required = pickup;
        });
    }

    function statusElement(form) {
        let element = form.querySelector('.inline-status');
        if (!element) {
            element = document.createElement('p');
            element.className = 'inline-status';
            element.setAttribute('role', 'status');
            form.appendChild(element);
        }
        return element;
    }

    async function submit(form) {
        const response = await fetch(form.action || location.href, {
            method: 'POST', body: new FormData(form), headers, credentials: 'same-origin',
        });
        if (response.redirected || response.status === 401) throw new Error('لطفاً دوباره وارد حساب کاربری شوید.');
        if (response.status === 403) throw new Error('درخواست تأیید نشد؛ صفحه را تازه کنید.');
        if (!response.headers.get('content-type')?.includes('application/json')) {
            throw new Error('درخواست انجام نشد؛ صفحه را تازه کنید و دوباره تلاش کنید.');
        }
        const data = await response.json();
        return { response, data };
    }

    function fieldErrors(form, errors) {
        form.querySelectorAll('[aria-invalid]').forEach(input => input.removeAttribute('aria-invalid'));
        form.querySelectorAll('.field-errors').forEach(element => element.replaceChildren());
        const summary = form.querySelector('.ajax-form-errors') || statusElement(form);
        summary.replaceChildren();
        for (const [name, messages] of Object.entries(errors)) {
            const group = form.querySelector(`[data-field="${name}"]`);
            const target = group?.querySelector('.field-errors') || summary;
            for (const error of messages) {
                const message = document.createElement('p');
                message.textContent = error.message;
                message.className = 'field-error';
                target.appendChild(message);
            }
            group?.querySelectorAll('input').forEach(input => input.setAttribute('aria-invalid', 'true'));
        }
        const focus = form.querySelector('[aria-invalid=true]:not([disabled])');
        focus?.focus({ preventScroll: true });
    }

    async function loadStep(url, push = true) {
        const response = await fetch(url, { credentials: 'same-origin' });
        if (new URL(response.url).pathname.startsWith('/login/')) throw new Error('لطفاً دوباره وارد حساب کاربری شوید.');
        if (!response.ok) throw new Error('مرحله بعد بارگذاری نشد؛ دوباره تلاش کنید.');
        const page = new DOMParser().parseFromString(await response.text(), 'text/html');
        const next = page.getElementById('main-content');
        if (!next) throw new Error('بارگذاری صفحه انجام نشد.');
        if (push) {
            history.replaceState({ ...history.state, shopStep: true }, '');
            history.pushState({ shopStep: true }, '', response.url);
        }
        document.getElementById('main-content').replaceChildren(...next.childNodes);
        document.title = page.title;
        deliveryFields();
        document.querySelectorAll('[data-step-form]').forEach(form => { form.noValidate = true; });
        const heading = document.querySelector('#main-content h1');
        heading?.setAttribute('tabindex', '-1');
        heading?.focus({ preventScroll: true });
    }

    function cartTotals(data) {
        document.querySelectorAll('[data-cart-total]').forEach(total => { total.textContent = format(data.total); });
        const empty = document.querySelector('[data-cart-empty]');
        if (empty) empty.hidden = data.count !== 0;
        const checkout = document.querySelector('[data-checkout-link]');
        if (checkout) checkout.hidden = data.count === 0;
    }

    document.addEventListener('change', event => {
        if (event.target.matches('[name=delivery_method]')) deliveryFields();
        if (event.target.matches('[data-quantity-form] input[name=quantity]')) {
            event.target.form.requestSubmit();
        }
    });

    document.addEventListener('click', async event => {
        const quantityButton = event.target.closest('[data-quantity-change]');
        if (quantityButton) {
            if (cartBusy) return;
            const input = quantityButton.form.querySelector('[name=quantity]');
            input.value = Math.max(1, Math.min(99, Number(input.value) + Number(quantityButton.dataset.quantityChange)));
            quantityButton.form.requestSubmit();
        }
        const link = event.target.closest('[data-step-link]');
        if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
        event.preventDefault();
        if (stepBusy) return;
        stepBusy = true;
        try { await loadStep(link.href); }
        catch (error) { statusElement(document.getElementById('main-content')).textContent = error.message; }
        finally { stepBusy = false; }
    });

    document.addEventListener('submit', async event => {
        const form = event.target;
        if (!form.matches('[data-step-form], [data-quantity-form], [data-remove-cart], [data-add-cart]')) return;
        event.preventDefault();
        if (form.dataset.busy === 'true' || (form.matches('[data-step-form]') && stepBusy)) return;
        const isCart = form.matches('[data-quantity-form], [data-remove-cart]');
        if (isCart && cartBusy) {
            const input = form.querySelector('[name=quantity]');
            if (input) input.value = input.dataset.saved;
            statusElement(form).textContent = 'لطفاً تا ثبت تغییر قبلی صبر کنید.';
            return;
        }
        if (isCart) cartBusy = true;
        form.dataset.busy = 'true';
        form.setAttribute('aria-busy', 'true');
        const isStep = form.matches('[data-step-form]');
        if (isStep) stepBusy = true;
        const status = statusElement(form);
        const buttons = [...form.querySelectorAll('button')];
        buttons.forEach(button => { button.disabled = true; });
        status.textContent = 'در حال ثبت…';
        const quantity = form.querySelector('[name=quantity]');
        try {
            const request = submit(form);
            if (quantity) quantity.disabled = true;
            const { response, data } = await request;
            if (data.errors) {
                status.textContent = '';
                fieldErrors(form, data.errors);
                return;
            }
            if (!response.ok) throw new Error(data.error || 'ثبت تغییرات انجام نشد.');
            if (isStep) {
                try { await loadStep(data.redirect); }
                catch (error) {
                    status.textContent = 'اطلاعات ثبت شد. برای ادامه کلیک کنید: ';
                    const link = document.createElement('a');
                    link.href = data.redirect;
                    link.textContent = 'ادامه';
                    status.appendChild(link);
                }
            } else if (form.matches('[data-quantity-form]')) {
                quantity.value = data.quantity;
                quantity.dataset.saved = data.quantity;
                form.closest('[data-cart-row]').querySelector('[data-line-total]').textContent = format(data.line_total);
                cartTotals(data);
                status.textContent = 'ذخیره شد';
            } else if (form.matches('[data-remove-cart]')) {
                const row = form.closest('[data-cart-row]');
                const nextFocus = row.nextElementSibling?.querySelector('a, button') || document.querySelector('.cart-summary a:not([hidden])');
                row.remove();
                cartTotals(data);
                nextFocus?.focus({ preventScroll: true });
            } else {
                status.textContent = data.message;
            }
        } catch (error) {
            if (quantity) quantity.value = quantity.dataset.saved;
            status.textContent = error.name === 'TypeError' ? 'ارتباط با سرور برقرار نشد؛ دوباره تلاش کنید.' : error.message;
        } finally {
            buttons.forEach(button => { button.disabled = false; });
            if (quantity) quantity.disabled = false;
            form.dataset.busy = 'false';
            form.removeAttribute('aria-busy');
            if (isCart) cartBusy = false;
            if (isStep) stepBusy = false;
        }
    });

    window.addEventListener('popstate', event => {
        if (!event.state?.shopStep) return;
        loadStep(location.href, false).catch(() => location.reload());
    });
    deliveryFields();
    document.querySelectorAll('[data-step-form]').forEach(form => { form.noValidate = true; });
    document.querySelectorAll('[data-quantity-form]').forEach(form => { form.noValidate = true; });
})();
