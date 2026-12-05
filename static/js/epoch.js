/* Epoch page: switch line of sight for every image and download link at once,
 * and drive the JS9 viewer. */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var cfg = JSON.parse(document.getElementById("epoch-data").textContent);
    var select = document.getElementById("axis-select");
    var extensions = document.getElementById("js9-ext");

    Array.prototype.forEach.call(
      document.querySelectorAll(".gallery img"), window.GCMC.track);

    /* The axis to use for one image type: the chosen one if that type was
     * computed along it, otherwise that type's own default. Slices usually
     * exist along z only, while projections exist along all three axes. */
    function axisFor(itype, chosen) {
      return itype.axes.indexOf(chosen) >= 0 ? chosen : itype.axes[0];
    }

    function update() {
      var chosen = select.value;

      cfg.itypes.forEach(function (itype) {
        var axis = axisFor(itype, chosen);
        var view = Object.assign({}, cfg);
        var base = window.GCMC.stem(view, itype.name, axis);
        var fitsURL = window.GCMC.fileURL(view, cfg.epoch, base + ".fits");
        var downloads = document.querySelector(
          '.downloads[data-itype="' + itype.name + '"]');
        var section = document.getElementById("section-" + itype.name);

        itype.fields.forEach(function (field) {
          var img = section.querySelector('img[data-field="' + field + '"]');
          if (img) img.src = window.GCMC.fileURL(view, cfg.epoch, base + "_" + field + ".png");
        });

        var fits = downloads.querySelector(".dl-fits");
        fits.href = fitsURL;
        fits.textContent = "FITS file (" + axis + "-axis)";

        var region = downloads.querySelector(".dl-region");
        if (region) {
          region.href = window.GCMC.fileURL(view, cfg.epoch, base + ".reg");
          region.textContent = "ds9 region file (" + axis + "-axis)";
        }

        var js9 = downloads.querySelector(".dl-js9");
        if (js9) {
          js9.textContent = "Open in JS9 below (" + axis + "-axis)";
          js9.onclick = function (event) {
            event.preventDefault();
            load(fitsURL, itype.js9);
            document.getElementById("js9").scrollIntoView({behavior: "smooth"});
          };
        }

        // Flag types that could not follow the chosen line of sight.
        section.classList.toggle("axis-mismatch", axis !== chosen);
      });
    }

    /* --- JS9 ------------------------------------------------------------- */
    function ready() {
      return typeof window.JS9 !== "undefined" && typeof JS9.Load === "function";
    }

    function populateExtensions() {
      extensions.innerHTML = "";
      var data = JS9.GetImageData(false);
      if (!data || !data.hdus) return;
      data.hdus.forEach(function (hdu) {
        if (!hdu.name || hdu.name === "STDGTI") return;
        var option = document.createElement("option");
        option.textContent = hdu.name;
        extensions.appendChild(option);
      });
      extensions.disabled = extensions.options.length === 0;
    }

    function load(url, extension) {
      if (!ready()) {
        window.open(url, "_blank");
        return;
      }
      JS9.CloseImage();
      JS9.Load(extension ? url + "[" + extension + "]" : url,
               {onload: populateExtensions});
    }

    extensions.addEventListener("change", function () {
      if (ready()) JS9.DisplayExtension(extensions.selectedIndex);
    });

    select.addEventListener("change", function () {
      if (ready()) {
        JS9.CloseImage();
        extensions.innerHTML = "";
        extensions.disabled = true;
      }
      update();
    });

    update();
  });
})();
