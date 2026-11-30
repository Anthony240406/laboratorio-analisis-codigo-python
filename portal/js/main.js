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
    }
    if (headerState) {
      headerState.textContent = "URL pendiente";
      headerState.classList.remove("is-ready");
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
    }
    if (headerState) {
      headerState.textContent = "Enlace listo";
      headerState.classList.add("is-ready");
    }
  }

  if (!rawUrl) {
    setPending("El botón se activará cuando se publique la URL pública de Streamlit.");
    return;
  }

  try {
    var parsed = new URL(rawUrl);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error("Protocolo no admitido");
    }
    setReady(parsed.href);
  } catch (error) {
    setPending("La URL configurada no es válida. Use una dirección http o https en portal/js/config.js.");
    if (headerState) {
      headerState.textContent = "URL no válida";
    }
  }
}());
