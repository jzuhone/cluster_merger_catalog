/* Simulation page: step through epochs with a slider, switch line of sight. */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var cfg = JSON.parse(document.getElementById("sim-data").textContent);
    var images = Array.prototype.slice.call(
      document.querySelectorAll(".gallery img[data-field]"));
    var range = document.getElementById("epoch-range");
    var label = document.getElementById("epoch-label");
    var link = document.getElementById("epoch-link");
    var buttons = document.getElementById("axis-buttons");

    var axis = cfg.axes.indexOf("z") >= 0 ? "z" : cfg.axes[0];
    images.forEach(window.GCMC.track);

    cfg.axes.forEach(function (name) {
      var button = document.createElement("button");
      button.type = "button";
      button.textContent = name;
      button.dataset.axis = name;
      button.addEventListener("click", function () {
        axis = name;
        update();
      });
      buttons.appendChild(button);
    });

    function update() {
      var index = Number(range.value);
      var epoch = cfg.epochs[index];
      // Config for the epoch currently under the slider.
      var view = Object.assign({}, cfg, {epoch: epoch});
      var base = window.GCMC.stem(view, "proj", axis);

      label.textContent = cfg.labels[index] + ", " + axis + " projection";
      link.href = cfg.pageDir + "/" + epoch + ".html";
      images.forEach(function (img) {
        img.src = window.GCMC.fileURL(view, epoch, base + "_" + img.dataset.field + ".png");
      });
      Array.prototype.forEach.call(buttons.children, function (button) {
        button.classList.toggle("active", button.dataset.axis === axis);
        button.setAttribute("aria-pressed", button.dataset.axis === axis);
      });
      range.setAttribute("aria-valuetext", cfg.labels[index]);
    }

    range.addEventListener("input", update);
    document.getElementById("epoch-prev").addEventListener("click", function () {
      range.stepDown();
      update();
    });
    document.getElementById("epoch-next").addEventListener("click", function () {
      range.stepUp();
      update();
    });

    document.getElementById("sim-controls").hidden = false;
    update();
  });
})();
