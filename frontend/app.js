const apiBase = window.location.origin;
const submitBtn = document.getElementById('submitBtn');
const messageEl = document.getElementById('message');
const categoryEl = document.getElementById('category');
const resultEl = document.getElementById('result');

submitBtn.addEventListener('click', async () => {
  resultEl.textContent = 'Submitting...';

  try {
    const response = await fetch(`${apiBase}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: messageEl.value,
        category: categoryEl.value,
      }),
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || 'Request failed');
    }

    resultEl.textContent = JSON.stringify(data, null, 2);
  } catch (error) {
    resultEl.textContent = `Error: ${error.message}`;
  }
});
