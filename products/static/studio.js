// Progressive enhancement only: navigation and all forms work without JavaScript.
document.querySelectorAll('[data-refresh]').forEach(button => {
  button.addEventListener('click', () => window.location.reload());
});
document.querySelectorAll('form').forEach(form => {
  form.addEventListener('submit', () => {
    const button = form.querySelector('button[type="submit"], button:not([type])');
    if (button && form.method === 'post') {
      // Delay until the browser has collected successful controls.
      setTimeout(() => { button.disabled = true; button.textContent = 'Saving…'; }, 0);
    }
  });
});
window.addEventListener('pageshow', event => { if (event.persisted) window.location.reload(); });
