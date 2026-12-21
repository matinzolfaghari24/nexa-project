const searchBox = document.querySelector('.product-search');
if (searchBox) {
    const input = searchBox.querySelector('input');
    const results = document.getElementById('search-results');
    const status = document.getElementById('search-status');
    let timer;
    let controller;
    let version = 0;

    function closeSearch() {
        clearTimeout(timer);
        if (controller) controller.abort();
        version += 1;
        results.replaceChildren();
        results.hidden = true;
        status.textContent = '';
    }

    input.addEventListener('input', function () {
        closeSearch();
        const query = input.value.trim();
        if (query.length < 2) return;
        const currentVersion = version;
        timer = setTimeout(async function () {
            controller = new AbortController();
            status.textContent = 'در حال جست‌وجو…';
            try {
                const url = new URL(searchBox.dataset.searchUrl, window.location.origin);
                url.searchParams.set('q', query);
                const response = await fetch(url, { signal: controller.signal });
                if (!response.ok) throw new Error('search failed');
                const data = await response.json();
                if (currentVersion !== version) return;
                for (const product of data.results) {
                    const link = document.createElement('a');
                    link.className = 'search-result';
                    link.href = product.url;
                    const image = document.createElement('img');
                    image.src = product.image;
                    image.alt = '';
                    const name = document.createElement('span');
                    name.textContent = product.name;
                    const price = document.createElement('small');
                    price.textContent = Number(product.price).toLocaleString('fa-IR') + ' تومان';
                    link.append(image, name, price);
                    results.appendChild(link);
                }
                results.hidden = data.results.length === 0;
                status.textContent = data.results.length
                    ? data.results.length.toLocaleString('fa-IR') + ' محصول پیدا شد.'
                    : 'محصولی پیدا نشد.';
            } catch (error) {
                if (error.name !== 'AbortError' && currentVersion === version) {
                    status.textContent = 'جست‌وجو انجام نشد؛ اتصال را بررسی و دوباره تایپ کنید.';
                }
            }
        }, 300);
    });

    searchBox.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') {
            closeSearch();
            input.focus();
        }
        if (event.key === 'ArrowDown' && event.target === input && !results.hidden) {
            event.preventDefault();
            results.querySelector('a')?.focus();
        }
    });
    document.addEventListener('click', function (event) {
        if (!searchBox.contains(event.target)) closeSearch();
    });
    searchBox.addEventListener('focusout', function (event) {
        if (!searchBox.contains(event.relatedTarget)) closeSearch();
    });
}
