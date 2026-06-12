const API_BASE = '/api';

async function checkHealth() {
    const el = document.getElementById('status');
    try {
        const res = await fetch(`${API_BASE}/health`);
        const data = await res.json();
        el.className = 'status ok';
        const models = data.available_models || [];
        const txt = models.length
            ? `Ollama: ${data.model} (${models.length} моделей)`
            : `Ollama: ${data.model} — нет моделей`;
        el.querySelector('span:last-child').textContent = txt;
    } catch (e) {
        el.className = 'status error';
        el.querySelector('span:last-child').textContent = 'Сервер недоступен';
    }
}

async function analyzeName() {
    const input = document.getElementById('nameInput');
    const resultEl = document.getElementById('singleResult');
    const name = input.value.trim();

    if (!name) {
        resultEl.className = 'result-box error';
        resultEl.innerHTML = '<pre>Введите имя</pre>';
        resultEl.classList.remove('hidden');
        return;
    }

    resultEl.classList.remove('hidden');
    resultEl.className = 'result-box';
    resultEl.innerHTML = '<pre>Загрузка...</pre>';

    try {
        const res = await fetch(`${API_BASE}/analyze-name`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name }),
        });

        const data = await res.json();

        if (!res.ok) {
            resultEl.className = 'result-box error';
            const msg = data.detail?.hint || data.detail?.message || JSON.stringify(data, null, 2);
            resultEl.innerHTML = `<pre>${typeof msg === 'string' ? msg : JSON.stringify(data, null, 2)}</pre>`;
            return;
        }

        resultEl.className = 'result-box success';
        resultEl.innerHTML = `
            <dl class="result-grid">
                <dt>Пол:</dt>
                <dd>${data.gender}</dd>
                <dt>Официальное имя:</dt>
                <dd>${data.full_name || '—'}</dd>
                <dt>Исправленное:</dt>
                <dd>${data.corrected_input || '—'}</dd>
            </dl>
        `;
    } catch (e) {
        resultEl.className = 'result-box error';
        resultEl.innerHTML = `<pre>Ошибка: ${e.message}</pre>`;
    }
}

async function analyzeCsv() {
    const fileInput = document.getElementById('csvFile');
    const resultEl = document.getElementById('csvResult');

    if (!fileInput.files || !fileInput.files[0]) {
        resultEl.className = 'result-box error';
        resultEl.innerHTML = '<pre>Выберите CSV-файл</pre>';
        resultEl.classList.remove('hidden');
        return;
    }

    resultEl.classList.remove('hidden');
    resultEl.className = 'result-box';
    resultEl.innerHTML = '<pre>Обработка...</pre>';

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);

    try {
        const res = await fetch(`${API_BASE}/analyze-csv`, {
            method: 'POST',
            body: formData,
        });

        if (!res.ok) {
            const err = await res.json();
            resultEl.className = 'result-box error';
            resultEl.innerHTML = `<pre>${JSON.stringify(err, null, 2)}</pre>`;
            return;
        }

        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'analyzed_names.csv';
        a.textContent = 'Скачать результат (analyzed_names.csv)';
        a.style.color = 'var(--accent)';

        resultEl.className = 'result-box success';
        resultEl.innerHTML = '<p>Готово! </p>';
        resultEl.appendChild(a);
    } catch (e) {
        resultEl.className = 'result-box error';
        resultEl.innerHTML = `<pre>Ошибка: ${e.message}</pre>`;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    checkHealth();

    document.getElementById('analyzeBtn').addEventListener('click', analyzeName);
    document.getElementById('nameInput').addEventListener('keydown', (e) => {
        if (e.key === 'Enter') analyzeName();
    });

    document.getElementById('csvFile').addEventListener('change', (e) => {
        document.getElementById('analyzeCsvBtn').disabled = !e.target.files?.length;
    });
    document.getElementById('analyzeCsvBtn').addEventListener('click', analyzeCsv);
});
