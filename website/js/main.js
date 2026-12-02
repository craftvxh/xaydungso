// Gắn liên kết tải xuống / bản phát hành từ js/config.js.
(function () {
  var cfg = window.XDS_CONFIG;
  if (!cfg || !cfg.REPO) return;
  var repoUrl = 'https://github.com/' + cfg.REPO;
  var urls = {
    download: repoUrl + '/releases/latest/download/' + encodeURIComponent(cfg.RELEASE_ASSET),
    releases: repoUrl + '/releases',
    repo: repoUrl,
    readme: repoUrl + '#readme',
  };
  document.querySelectorAll('[data-link]').forEach(function (el) {
    var url = urls[el.getAttribute('data-link')];
    if (url) el.setAttribute('href', url);
  });
  if (cfg.VERSION_LABEL) {
    document.querySelectorAll('[data-version]').forEach(function (el) {
      el.textContent = cfg.VERSION_LABEL;
    });
  }
})();

// Mô phỏng ứng dụng ở đầu trang: đổi màn khi bấm, tự chuyển cho tới lần bấm đầu tiên.
(function () {
  var root = document.querySelector('[data-mockup]');
  if (!root) return;
  var INTERVAL = 6000;
  var tabs = Array.prototype.slice.call(root.querySelectorAll('[role="tab"]'));
  var pills = Array.prototype.slice.call(root.querySelectorAll('.mock-tabs__item'));
  var order = tabs.map(function (t) { return t.getAttribute('data-screen'); });
  var current = 0;
  var timer = null;
  var stopped = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var visible = false;

  root.style.setProperty('--mock-interval', INTERVAL / 1000 + 's');

  function show(index) {
    current = (index + order.length) % order.length;
    var name = order[current];
    tabs.forEach(function (tab, i) {
      var on = i === current;
      tab.classList.toggle('is-active', on);
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
      tab.tabIndex = on ? 0 : -1;
      var panel = document.getElementById(tab.getAttribute('aria-controls'));
      if (!panel) return;
      if (on) {
        panel.hidden = false;
        panel.classList.remove('is-entering');
        void panel.offsetWidth; // restart the entry animation
        panel.classList.add('is-entering');
      } else {
        panel.hidden = true;
      }
    });
    pills.forEach(function (pill) {
      var on = pill.getAttribute('data-screen') === name;
      pill.classList.remove('is-active');
      if (on) {
        void pill.offsetWidth; // restart the progress bar
        pill.classList.add('is-active');
      }
    });
  }

  function schedule() {
    clearTimeout(timer);
    var playing = !stopped && visible && !document.hidden;
    root.classList.toggle('is-playing', playing);
    if (playing) {
      timer = setTimeout(function () {
        show(current + 1);
        schedule();
      }, INTERVAL);
    }
  }

  function pick(index, focus) {
    stopped = true;
    show(index);
    schedule();
    if (focus) tabs[current].focus();
  }

  tabs.forEach(function (tab, i) {
    tab.addEventListener('click', function () { pick(i, false); });
    tab.addEventListener('keydown', function (e) {
      var key = e.key;
      if (key === 'ArrowDown' || key === 'ArrowRight') pick(current + 1, true);
      else if (key === 'ArrowUp' || key === 'ArrowLeft') pick(current - 1, true);
      else if (key === 'Home') pick(0, true);
      else if (key === 'End') pick(order.length - 1, true);
      else return;
      e.preventDefault();
    });
  });
  pills.forEach(function (pill) {
    pill.addEventListener('click', function () {
      pick(order.indexOf(pill.getAttribute('data-screen')), false);
    });
  });

  document.addEventListener('visibilitychange', schedule);
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (entries) {
      visible = entries[0].isIntersecting;
      schedule();
    }, { threshold: 0.4 }).observe(root);
  } else {
    visible = true;
    schedule();
  }
})();
