document.addEventListener("DOMContentLoaded", function () {
  var streamSelect = document.getElementById("stream-select");
  var streamSections = document.querySelectorAll(".stream-section");

  function showStream(streamId) {
    streamSections.forEach(function (section) {
      var id = section.dataset.streamId;
      section.hidden = id !== streamId;
    });
  }

  streamSelect.addEventListener("change", function () {
    var streamId = streamSelect.value;
    showStream(streamId);
  });

  // Show first stream with algorithms if none selected
  if (!streamSelect.value && streamSections.length) {
    var firstWithAlgos = Array.prototype.find.call(streamSections, function (s) {
      return s.querySelectorAll(".card").length > 0;
    });
    if (firstWithAlgos) {
      streamSelect.value = firstWithAlgos.dataset.streamId;
      showStream(firstWithAlgos.dataset.streamId);
    }
  }

  var cards = document.querySelectorAll(".card[data-algo-id]");
  cards.forEach(function (card) {
    var algoId = card.dataset.algoId;
    var inputEl = card.querySelector(".card-input");
    var outputEl = card.querySelector(".card-output");

    if (!inputEl || !outputEl) return;

    function updateOutput() {
      var value = inputEl.value.trim();
      if (!value) {
        outputEl.textContent = "";
        outputEl.dataset.empty = "true";
        return;
      }
      outputEl.dataset.empty = "";

      fetch("/api/calculate/" + encodeURIComponent(algoId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ value: value }),
      })
        .then(function (res) {
          return res.json();
        })
        .then(function (data) {
          outputEl.textContent = data.output != null ? String(data.output) : "—";
        })
        .catch(function () {
          outputEl.textContent = "Error";
        });
    }

    inputEl.addEventListener("input", updateOutput);
    inputEl.addEventListener("change", updateOutput);
  });
});
