// Interface-only helpers (password visibility + strength meter). No security logic lives here.
document.querySelectorAll('.toggle-pw').forEach(function (btn) {
  btn.addEventListener('click', function () {
    var input = btn.parentElement.querySelector('input');
    var show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    btn.textContent = show ? 'Hide' : 'Show';
  });
});
var pw = document.querySelector('input[name="password"]');
var bar = document.querySelector('.meter span');
if (pw && bar && document.querySelector('.meter')) {
  pw.addEventListener('input', function () {
    var v = pw.value, s = 0;
    if (v.length >= 8) s++; if (/[A-Za-z]/.test(v) && /\d/.test(v)) s++; if (v.length >= 12) s++; if (/[^A-Za-z0-9]/.test(v)) s++;
    bar.style.width = (s * 25) + '%';
    bar.style.background = ['#ff5d73', '#ff5d73', '#ffb84d', '#00d4aa', '#00d4aa'][s];
  });
}
