(function () {
  'use strict';

  document.documentElement.classList.add('has-js');
  var nav = document.querySelector('.site-nav');
  var progress = document.createElement('div');
  progress.className = 'scroll-progress';
  progress.setAttribute('aria-hidden', 'true');
  document.body.appendChild(progress);

  function onScroll() {
    var y = window.scrollY || window.pageYOffset || 0;
    var max = document.documentElement.scrollHeight - window.innerHeight;
    var ratio = max > 0 ? Math.min(1, Math.max(0, y / max)) : 0;
    progress.style.transform = 'scaleX(' + ratio + ')';
    if (nav) nav.classList.toggle('is-scrolled', y > 40);
  }

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onScroll);
  onScroll();

  var menuButton = document.querySelector('.nav-toggle');
  if (nav && menuButton) {
    function setMenu(open) {
      nav.classList.toggle('is-open', open);
      menuButton.setAttribute('aria-expanded', String(open));
      menuButton.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    }
    menuButton.addEventListener('click', function () {
      setMenu(!nav.classList.contains('is-open'));
    });
    var primaryLinks = menuButton.parentNode.querySelector('.links');
    if (primaryLinks) {
      Array.prototype.forEach.call(primaryLinks.querySelectorAll('a'), function (link) {
        link.addEventListener('click', function () { setMenu(false); });
      });
    }
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && nav.classList.contains('is-open')) {
        setMenu(false);
        menuButton.focus();
      }
    });
  }

  var reveals = document.querySelectorAll('[data-reveal]');
  if ('IntersectionObserver' in window) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    Array.prototype.forEach.call(reveals, function (el) { observer.observe(el); });
  } else {
    Array.prototype.forEach.call(reveals, function (el) { el.classList.add('is-visible'); });
  }

  if (window.matchMedia && window.matchMedia('(pointer: fine)').matches) {
    var preview = document.createElement('div');
    preview.className = 'hover-preview';
    preview.setAttribute('aria-hidden', 'true');
    var image = document.createElement('img');
    image.alt = '';
    preview.appendChild(image);
    document.body.appendChild(preview);

    Array.prototype.forEach.call(document.querySelectorAll('[data-preview]'), function (el) {
      el.addEventListener('pointerenter', function () {
        var src = el.getAttribute('data-preview');
        if (src && image.getAttribute('src') !== src) image.src = src;
        preview.classList.add('is-visible');
      });
      el.addEventListener('pointermove', function (event) {
        preview.style.left = event.clientX + 24 + 'px';
        preview.style.top = event.clientY + 24 + 'px';
      });
      el.addEventListener('pointerleave', function () {
        preview.classList.remove('is-visible');
      });
    });
  }

  var sheetFrame = document.getElementById('sheet-frame');
  if (sheetFrame) {
    var pdf = sheetFrame.getAttribute('data-pdf');
    var sheetButtons = Array.prototype.slice.call(document.querySelectorAll('[data-sheet]'));
    var readerCurrent = document.querySelector('.reader-current');
    var readerOpen = document.getElementById('reader-open');

    sheetButtons.forEach(function (button) {
      button.addEventListener('click', function () {
        var number = button.getAttribute('data-sheet');
        var num = number.length < 2 ? '0' + number : number;
        var label = button.getAttribute('data-label') || '';
        var doc = button.getAttribute('data-pdf') || pdf;
        var isAtlas = button.getAttribute('data-kind') === 'atlas';
        var name = isAtlas ? 'diagnostics page ' : 'sheet ';
        sheetFrame.src = doc + '?sheet=' + number + '#page=' + number;
        sheetFrame.title = 'Preliminary site assessment ' + name + num;
        sheetButtons.forEach(function (other) {
          other.setAttribute('aria-pressed', String(other === button));
        });
        if (readerCurrent) {
          readerCurrent.textContent = (isAtlas ? 'Diagnostics ' : 'Sheet ') + num + ' · ' + label;
        }
        if (readerOpen) {
          readerOpen.href = doc + '#page=' + number;
          readerOpen.textContent = 'Open ' + name + num + ' in a new tab';
        }
      });
    });
  }
})();
