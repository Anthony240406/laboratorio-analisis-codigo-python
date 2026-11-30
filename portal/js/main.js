(function () {
  "use strict";

  var config = window.PORTAL_CONFIG || {};
  var rawUrl = typeof config.streamlitUrl === "string" ? config.streamlitUrl.trim() : "";
  var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-launch]"));
  var status = document.getElementById("access-status");
  var headerState = document.getElementById("header-state");

  function setPending(message) {
    buttons.forEach(function (button) {
      button.disabled = true;
    });
    if (status) {
      status.textContent = message;
      status.classList.remove("is-invalid");
    }
    if (headerState) {
      headerState.textContent = "URL pendiente";
      headerState.classList.remove("is-ready", "is-invalid");
    }
  }

  function setReady(url) {
    buttons.forEach(function (button) {
      button.disabled = false;
      button.addEventListener("click", function () {
        window.open(url, "_blank", "noopener,noreferrer");
      });
    });
    if (status) {
      status.textContent = "Enlace configurado. El prototipo se abrirá en una pestaña nueva.";
      status.classList.remove("is-invalid");
    }
    if (headerState) {
      headerState.textContent = "Enlace listo";
      headerState.classList.add("is-ready");
      headerState.classList.remove("is-invalid");
    }
  }

  function validHttpUrl(value) {
    try {
      var parsed = new URL(value);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
        return null;
      }
      return parsed.href;
    } catch (error) {
      return null;
    }
  }

  var readyUrl = rawUrl ? validHttpUrl(rawUrl) : null;
  if (!rawUrl) {
    setPending("El botón se activará cuando se publique la URL pública de Streamlit.");
  } else if (!readyUrl) {
    setPending("La URL configurada no es válida. Use una dirección http o https en portal/js/config.js.");
    if (status) {
      status.classList.add("is-invalid");
    }
    if (headerState) {
      headerState.textContent = "URL no válida";
      headerState.classList.add("is-invalid");
    }
  } else {
    setReady(readyUrl);
  }

  function bindToggle(buttonId, targetId, className) {
    var button = document.getElementById(buttonId);
    var target = document.getElementById(targetId);
    if (!button || !target) {
      return;
    }
    button.addEventListener("click", function () {
      var isOpen = target.classList.toggle(className);
      button.setAttribute("aria-expanded", String(isOpen));
    });
  }

  bindToggle("nav-toggle", "primary-nav", "is-open");
  bindToggle("toc-toggle", "toc-shell", "is-open");

  var progressBar = document.getElementById("reading-progress-bar");
  var backToTop = document.getElementById("back-to-top");

  function updateScrollState() {
    var doc = document.documentElement;
    var max = doc.scrollHeight - window.innerHeight;
    var ratio = max > 0 ? window.scrollY / max : 0;
    if (progressBar) {
      var clamped = Math.min(1, Math.max(0, ratio));
      progressBar.style.transform = "scaleX(" + clamped.toFixed(4) + ")";
    }
    if (backToTop) {
      backToTop.classList.toggle("is-visible", window.scrollY > 620);
    }
  }

  window.addEventListener("scroll", updateScrollState, { passive: true });
  window.addEventListener("resize", updateScrollState);
  updateScrollState();

  if (backToTop) {
    backToTop.addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  var sections = Array.prototype.slice.call(document.querySelectorAll("main section[id]"));
  var tocLinks = Array.prototype.slice.call(document.querySelectorAll(".toc a[href^='#']"));

  function markActive(id) {
    tocLinks.forEach(function (link) {
      if (link.getAttribute("href") === "#" + id) {
        link.setAttribute("aria-current", "location");
      } else {
        link.removeAttribute("aria-current");
      }
    });
  }

  if (sections.length && tocLinks.length) {
    markActive(sections[0].id);
  }

  if (sections.length && tocLinks.length && "IntersectionObserver" in window) {
    var observer = new IntersectionObserver(
      function (entries) {
        var visible = entries
          .filter(function (entry) {
            return entry.isIntersecting;
          })
          .sort(function (a, b) {
            return b.intersectionRatio - a.intersectionRatio;
          });
        if (visible.length) {
          markActive(visible[0].target.id);
        }
      },
      { rootMargin: "-24% 0px -64% 0px", threshold: [0, 0.1, 0.35, 0.7] }
    );
    sections.forEach(function (section) {
      observer.observe(section);
    });
  }

  var configLinks = Array.prototype.slice.call(document.querySelectorAll("[data-config-link]"));
  var linkKeys = {
    repository: "repositoryUrl",
    documentation: "documentationUrl"
  };

  configLinks.forEach(function (link) {
    var key = linkKeys[link.getAttribute("data-config-link")];
    var url = key ? validHttpUrl(config[key] || "") : null;
    if (!url) {
      link.hidden = true;
      return;
    }
    link.href = url;
    link.setAttribute("target", "_blank");
    link.setAttribute("rel", "noopener noreferrer");
  });

  function closePanel(panelId, toggleId) {
    var panel = document.getElementById(panelId);
    var toggle = document.getElementById(toggleId);
    if (!panel || !panel.classList.contains("is-open")) {
      return;
    }
    panel.classList.remove("is-open");
    if (toggle) {
      toggle.setAttribute("aria-expanded", "false");
    }
  }

  tocLinks.forEach(function (link) {
    link.addEventListener("click", function () {
      closePanel("toc-shell", "toc-toggle");
    });
  });

  var navLinks = Array.prototype.slice.call(document.querySelectorAll(".site-nav a[href^='#']"));
  navLinks.forEach(function (link) {
    link.addEventListener("click", function () {
      closePanel("primary-nav", "nav-toggle");
    });
  });

  var codeBlocks = Array.prototype.slice.call(document.querySelectorAll(".code-block"));
  codeBlocks.forEach(function (block) {
    if (!navigator.clipboard || !navigator.clipboard.writeText) {
      return;
    }
    var shell = document.createElement("div");
    shell.className = "code-shell";
    block.parentNode.insertBefore(shell, block);
    shell.appendChild(block);

    var copyButton = document.createElement("button");
    copyButton.className = "copy-button";
    copyButton.type = "button";
    copyButton.textContent = "Copiar";
    copyButton.setAttribute("aria-label", "Copiar el contenido de este bloque de código");
    copyButton.addEventListener("click", function () {
      navigator.clipboard.writeText(block.textContent).then(function () {
        copyButton.textContent = "Copiado";
        window.setTimeout(function () {
          copyButton.textContent = "Copiar";
        }, 1800);
      }).catch(function () {
        copyButton.textContent = "No disponible";
        window.setTimeout(function () {
          copyButton.textContent = "Copiar";
        }, 1800);
      });
    });
    shell.appendChild(copyButton);
  });
}());
