// Live Present/Absent/Late/Leave counts and "Mark All Present".
const register = document.getElementById('register');
if (register) {
  const update = () => register.querySelectorAll('[data-count]').forEach((el) => {
    el.textContent = register.querySelectorAll(`input[value="${el.dataset.count}"]:checked`).length;
  });
  register.addEventListener('change', update);
  document.querySelector('[data-all-present]')?.addEventListener('click', () => {
    register.querySelectorAll('input[value="Present"]').forEach((input) => { input.checked = true; });
    update();
  });
  update();
}
