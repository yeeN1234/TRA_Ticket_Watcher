(function () {
  const stationGroups = window.TRA_STATION_GROUPS || {};
  const modal = document.querySelector("[data-station-modal]");
  const stationList = document.querySelector("[data-station-list]");
  const regionButtons = Array.from(document.querySelectorAll("[data-region]"));
  let activeKind = "";

  function findRegionByStation(station) {
    if (!station) {
      return Object.keys(stationGroups)[0] || "";
    }

    for (const [region, stations] of Object.entries(stationGroups)) {
      if (stations.includes(station)) {
        return region;
      }
    }

    return Object.keys(stationGroups)[0] || "";
  }

  function activeInput() {
    return document.querySelector(`[data-station-input="${activeKind}"]`);
  }

  function renderStations(region) {
    const input = activeInput();
    const selectedStation = input ? input.value : "";
    stationList.innerHTML = "";

    regionButtons.forEach((button) => {
      button.classList.toggle("active", button.dataset.region === region);
    });

    for (const station of stationGroups[region] || []) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = station;
      button.classList.toggle("selected", station === selectedStation);
      button.addEventListener("click", function () {
        if (input) {
          input.value = station;
          input.dispatchEvent(new Event("change", { bubbles: true }));
        }
        closeModal();
      });
      stationList.appendChild(button);
    }
  }

  function openModal(kind) {
    activeKind = kind;
    const input = activeInput();
    const region = findRegionByStation(input ? input.value : "");
    modal.hidden = false;
    renderStations(region);

    if (window.gsap && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      gsap.fromTo(
        ".station-dialog",
        { autoAlpha: 0, y: 18, scale: 0.98 },
        { autoAlpha: 1, y: 0, scale: 1, duration: 0.22, ease: "power2.out" }
      );
    }
  }

  function closeModal() {
    if (!modal || modal.hidden) {
      return;
    }

    if (window.gsap && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      gsap.to(".station-dialog", {
        autoAlpha: 0,
        y: 12,
        scale: 0.98,
        duration: 0.16,
        ease: "power1.in",
        onComplete: function () {
          modal.hidden = true;
        },
      });
      return;
    }

    modal.hidden = true;
  }

  document.querySelectorAll("[data-open-station-picker]").forEach((button) => {
    button.addEventListener("click", function () {
      openModal(button.dataset.openStationPicker);
    });
  });

  document.querySelectorAll("[data-station-input]").forEach((input) => {
    input.addEventListener("click", function () {
      openModal(input.dataset.stationInput);
    });
  });

  document.querySelectorAll("[data-close-station-picker]").forEach((button) => {
    button.addEventListener("click", closeModal);
  });

  regionButtons.forEach((button) => {
    button.addEventListener("click", function () {
      renderStations(button.dataset.region);
    });
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeModal();
    }
  });
})();
