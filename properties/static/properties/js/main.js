/* Golden Gates - main site behaviour */
(function () {
  'use strict';

  function ready(fn) {
    if (document.readyState !== 'loading') {
      fn();
    } else {
      document.addEventListener('DOMContentLoaded', fn);
    }
  }

  ready(function () {
    var header = document.getElementById('site-header');
    var toggle = document.getElementById('nav-toggle');
    var nav = document.getElementById('primary-nav');

    // Sticky header shadow
    function onScroll() {
      if (window.scrollY > 8) {
        header.classList.add('scrolled');
      } else {
        header.classList.remove('scrolled');
      }
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();

    // Mobile navigation toggle
    if (toggle && nav) {
      function setNavOpen(open) {
        nav.classList.toggle('open', open);
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        toggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Toggle navigation menu');
        document.body.classList.toggle('no-scroll', open);
      }

      toggle.addEventListener('click', function () {
        setNavOpen(!nav.classList.contains('open'));
      });

      // Close when a link is tapped (mobile)
      nav.querySelectorAll('a').forEach(function (link) {
        link.addEventListener('click', function () {
          setNavOpen(false);
        });
      });

      // Close on Escape
      document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && nav.classList.contains('open')) {
          setNavOpen(false);
          toggle.focus();
        }
      });
    }

    // Mobile filters toggle (listing page)
    var filtersToggle = document.getElementById('filters-toggle');
    var filterSidebar = document.getElementById('filter-sidebar');
    if (filtersToggle && filterSidebar) {
      filtersToggle.addEventListener('click', function () {
        var open = filterSidebar.classList.toggle('open');
        filtersToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
    }

    // Property image gallery (thumbnail swap)
    var gallery = document.querySelector('[data-gallery]');
    if (gallery) {
      var mainImg = gallery.querySelector('[data-gallery-main]');
      var thumbs = gallery.querySelectorAll('[data-gallery-thumb]');
      thumbs.forEach(function (thumb) {
        thumb.addEventListener('click', function () {
          mainImg.src = thumb.getAttribute('data-gallery-thumb');
          mainImg.alt = thumb.getAttribute('data-alt') || mainImg.alt;
          thumbs.forEach(function (t) { t.classList.remove('active'); });
          thumb.classList.add('active');
        });
      });
    }

    // Subtle reveal-on-scroll (skipped when reduced motion is preferred)
    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var revealables = document.querySelectorAll('.reveal');
    if (reduceMotion || !('IntersectionObserver' in window)) {
      revealables.forEach(function (el) { el.classList.add('visible'); });
    } else if (revealables.length) {
      var observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add('visible');
            observer.unobserve(entry.target);
          }
        });
      }, { threshold: 0.12 });
      revealables.forEach(function (el) { observer.observe(el); });
    }

    // Fade images in once loaded (cards + gallery). The pending class is
    // applied by JS only, so images stay visible when JS is unavailable.
    var fadeImgs = document.querySelectorAll(
      '.property-card-media img, .gallery-main-img, .gallery-thumb img'
    );
    fadeImgs.forEach(function (img) {
      function loaded() {
        img.classList.remove('pending');
        img.classList.add('is-loaded');
      }
      if (img.complete && img.naturalWidth > 0) {
        loaded();
      } else {
        img.classList.add('pending');
        img.addEventListener('load', loaded);
        img.addEventListener('error', loaded);
      }
    });

    // Show a spinner on the submit button while a form navigates away
    // (search, filters and enquiry forms). Prevents accidental double-submits.
    document.querySelectorAll('form').forEach(function (form) {
      form.addEventListener('submit', function () {
        var button = form.querySelector('button[type="submit"]');
        if (button) {
          button.classList.add('loading');
          button.setAttribute('aria-busy', 'true');
          button.disabled = true;
        }
      });
    });
  });
})();
