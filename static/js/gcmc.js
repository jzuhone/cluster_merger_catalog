/* Shared helpers: URL construction and the image lightbox.
 *
 * File URLs are rebuilt here from a small per-page config rather than being
 * written into the HTML one by one, which keeps the pages small. */
(function () {
  "use strict";

  /* The filename stem shared by an epoch's FITS file and its rendered images. */
  function stem(cfg, itype, axis) {
    var base;
    if (itype === "galaxies") {
      base = [cfg.setName, cfg.simKey, cfg.epoch].join("_");
    } else {
      base = cfg.filespec
        .replace("{sim}", cfg.simKey)
        .replace("{epoch}", cfg.epoch);
    }
    return base + "_" + itype + "_" + axis;
  }

  /* Full download URL for one file belonging to one epoch. */
  function fileURL(cfg, epoch, filename) {
    return [cfg.dataUrl, cfg.prefix, epoch, encodeURIComponent(filename)].join("/");
  }

  /* Show a placeholder instead of a broken image icon when a file is missing. */
  function track(img) {
    img.classList.add("loading");
    img.addEventListener("load", function () {
      img.classList.remove("loading");
      img.closest("figure").classList.remove("unavailable");
    });
    img.addEventListener("error", function () {
      img.classList.remove("loading");
      img.closest("figure").classList.add("unavailable");
    });
  }

  /* Click-to-enlarge, using a native <dialog>. */
  function initLightbox() {
    var dialog = document.getElementById("lightbox");
    if (!dialog) return;
    var img = dialog.querySelector("img");
    var caption = dialog.querySelector(".lightbox-caption");

    document.addEventListener("click", function (event) {
      var zoom = event.target.closest(".zoom");
      if (zoom) {
        var source = zoom.querySelector("img");
        if (!source || !source.currentSrc) return;
        img.src = source.currentSrc;
        img.alt = source.alt;
        caption.textContent = source.alt;
        dialog.showModal();
        return;
      }
      // Clicking the backdrop or the close button dismisses the dialog.
      if (dialog.open && (event.target === dialog ||
                          event.target.closest(".lightbox-close"))) {
        dialog.close();
      }
    });
  }

  window.GCMC = {stem: stem, fileURL: fileURL, track: track};
  document.addEventListener("DOMContentLoaded", initLightbox);
})();
