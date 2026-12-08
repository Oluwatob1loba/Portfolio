(function () {
  'use strict';

  var figures = Array.prototype.slice.call(document.querySelectorAll('article figure'));
  var items = [];

  figures.forEach(function (figure) {
    var img = figure.querySelector('img');
    if (!img) return;
    figure.classList.add('zoomable');
    var caption = figure.querySelector('figcaption');
    var captionText = img.alt || '';
    if (caption) {
      var clone = caption.cloneNode(true);
      Array.prototype.forEach.call(clone.querySelectorAll('a'), function (link) {
        link.insertAdjacentText('beforebegin', ' · ');
      });
      captionText = clone.textContent.trim();
    }
    items.push({
      trigger: img,
      src: img.getAttribute('data-full') || img.currentSrc || img.src,
      alt: img.alt || '',
      pdf: img.getAttribute('data-pdf') || '',
      caption: captionText
    });
  });

  if (!items.length) return;

  var dialog = document.createElement('dialog');
  dialog.className = 'lightbox';
  dialog.setAttribute('aria-label', 'Image viewer');
  dialog.innerHTML =
    '<div class="lightbox-stage"><img class="lightbox-image" alt=""></div>' +
    '<div class="lightbox-bar">' +
      '<span class="lightbox-count" aria-live="polite"></span>' +
      '<span class="lightbox-caption"></span>' +
      '<span class="lightbox-zoom" aria-label="Zoom level"></span>' +
      '<a class="lightbox-pdf" target="_blank" rel="noopener" hidden>Sharp PDF &#8599;</a>' +
      '<span class="lightbox-actions">' +
        '<button type="button" data-action="prev" aria-label="Previous image">&#8592;</button>' +
        '<button type="button" data-action="zoom-out" aria-label="Zoom out">&#8722;</button>' +
        '<button type="button" data-action="reset" aria-label="Fit image to screen">Fit</button>' +
        '<button type="button" data-action="zoom-in" aria-label="Zoom in">+</button>' +
        '<button type="button" data-action="next" aria-label="Next image">&#8594;</button>' +
        '<button type="button" data-action="close" aria-label="Close viewer">&#10005;</button>' +
      '</span>' +
    '</div>';
  document.body.appendChild(dialog);

  var stage = dialog.querySelector('.lightbox-stage');
  var view = dialog.querySelector('.lightbox-image');
  var count = dialog.querySelector('.lightbox-count');
  var caption = dialog.querySelector('.lightbox-caption');
  var bar = dialog.querySelector('.lightbox-bar');
  var zoomLabel = dialog.querySelector('.lightbox-zoom');
  var pdfLink = dialog.querySelector('.lightbox-pdf');

  var index = 0;
  var scale = 1;
  var offsetX = 0;
  var offsetY = 0;
  var dragging = false;
  var dragX = 0;
  var dragY = 0;
  var lastTrigger = null;

  function applyTransform() {
    view.style.transform = 'translate3d(' + offsetX + 'px,' + offsetY + 'px,0) scale(' + scale + ')';
    dialog.setAttribute('data-zoomed', scale > 1 ? 'true' : 'false');
    zoomLabel.textContent = Math.round(scale * 100) + '%';
  }

  function setZoom(next) {
    scale = Math.max(1, Math.min(5, Math.round(next * 100) / 100));
    if (scale === 1) {
      offsetX = 0;
      offsetY = 0;
    }
    applyTransform();
  }

  function render() {
    var item = items[index];
    view.src = item.src;
    view.alt = item.alt;
    count.textContent = (index + 1) + ' / ' + items.length;
    caption.textContent = item.caption;
    if (item.pdf) {
      pdfLink.href = item.pdf;
      pdfLink.hidden = false;
    } else {
      pdfLink.removeAttribute('href');
      pdfLink.hidden = true;
    }
    scale = 1;
    offsetX = 0;
    offsetY = 0;
    applyTransform();
    [items[index - 1] || items[items.length - 1], items[index + 1] || items[0]].forEach(function (near) {
      if (near) {
        var preload = new Image();
        preload.src = near.src;
      }
    });
  }

  function show(i) {
    index = i;
    render();
    lastTrigger = items[i].trigger;
    if (typeof dialog.showModal === 'function') {
      dialog.showModal();
    } else {
      dialog.setAttribute('open', '');
    }
    document.body.classList.add('lightbox-open');
    bar.querySelector('[data-action="close"]').focus();
  }

  function close() {
    if (typeof dialog.close === 'function' && dialog.open) {
      dialog.close();
    } else {
      dialog.removeAttribute('open');
      cleanup();
    }
  }

  function cleanup() {
    document.body.classList.remove('lightbox-open');
    if (lastTrigger && typeof lastTrigger.focus === 'function') lastTrigger.focus();
  }

  function step(delta) {
    index = (index + delta + items.length) % items.length;
    render();
  }

  items.forEach(function (item, i) {
    var img = item.trigger;
    img.setAttribute('tabindex', '0');
    img.setAttribute('role', 'button');
    img.setAttribute('aria-label', 'Enlarge image: ' + item.alt);
    img.addEventListener('click', function (event) {
      event.preventDefault();
      event.stopPropagation();
      show(i);
    });
    img.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        show(i);
      }
    });
  });

  bar.addEventListener('click', function (event) {
    var button = event.target.closest('button[data-action]');
    if (!button) return;
    switch (button.getAttribute('data-action')) {
      case 'prev': step(-1); break;
      case 'next': step(1); break;
      case 'zoom-in': setZoom(scale + 0.25); break;
      case 'zoom-out': setZoom(scale - 0.25); break;
      case 'reset': setZoom(1); break;
      case 'close': close(); break;
    }
  });

  dialog.addEventListener('close', cleanup);
  dialog.addEventListener('click', function (event) {
    if (event.target === dialog || event.target === stage) close();
  });

  document.addEventListener('keydown', function (event) {
    if (!dialog.open) return;
    if (event.key === 'ArrowLeft') { event.preventDefault(); step(-1); }
    else if (event.key === 'ArrowRight') { event.preventDefault(); step(1); }
    else if (event.key === '+' || event.key === '=') { event.preventDefault(); setZoom(scale + 0.25); }
    else if (event.key === '-') { event.preventDefault(); setZoom(scale - 0.25); }
    else if (event.key === '0') { event.preventDefault(); setZoom(1); }
  });

  stage.addEventListener('wheel', function (event) {
    event.preventDefault();
    setZoom(scale + (event.deltaY < 0 ? 0.15 : -0.15));
  }, { passive: false });

  stage.addEventListener('dblclick', function () {
    setZoom(scale > 1 ? 1 : 2);
  });

  stage.addEventListener('pointerdown', function (event) {
    if (scale <= 1) return;
    dragging = true;
    dragX = event.clientX - offsetX;
    dragY = event.clientY - offsetY;
    if (stage.setPointerCapture) stage.setPointerCapture(event.pointerId);
    stage.classList.add('is-dragging');
  });

  stage.addEventListener('pointermove', function (event) {
    if (!dragging) return;
    offsetX = event.clientX - dragX;
    offsetY = event.clientY - dragY;
    applyTransform();
  });

  function endDrag() {
    dragging = false;
    stage.classList.remove('is-dragging');
  }
  stage.addEventListener('pointerup', endDrag);
  stage.addEventListener('pointercancel', endDrag);
})();
