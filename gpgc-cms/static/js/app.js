// Dialogs, menus, sign-in helpers.
document.addEventListener('click', (event) => {
  const el = event.target.closest('button, a');
  if (!event.target.closest('.bell')) document.querySelector('#alerts')?.classList.remove('open');
  if (!event.target.closest('#sidebar, [data-toggle="#sidebar"]')) document.querySelector('#sidebar')?.classList.remove('open');
  if (!el) return;
  const d = el.dataset;
  if (d.open) document.getElementById(d.open).showModal();
  if ('close' in d) el.closest('dialog').close();
  if (d.toggle) document.querySelector(d.toggle).classList.toggle('open');
  if ('print' in d) window.print();
  if (d.confirm && !window.confirm(d.confirm)) event.preventDefault();
  if (d.reveal) {
    const input = document.querySelector(d.reveal);
    input.type = input.type === 'password' ? 'text' : 'password';
  }
  if (d.role) {
    el.parentElement.querySelectorAll('button').forEach((b) => b.classList.toggle('active', b === el));
    document.getElementById('username').placeholder = `Your ${d.role.toLowerCase()} user ID`;
  }
});
document.querySelectorAll('[data-autosubmit]').forEach((form) => form.addEventListener('change', () => form.submit()));
