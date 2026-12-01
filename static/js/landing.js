// landing.js — video modal for the landing page hero.
//
// Vanilla JS, no dependencies. Wired up through data attributes so the
// markup stays the source of truth:
//   [data-video-modal-open]  — click opens the modal
//   [data-video-modal-close] — click closes it (close button, backdrop)
//
// The iframe's src is held in data-src and only written into the DOM while
// the modal is open. Removing it on close is what stops playback; a YouTube
// embed keeps playing in the background if it is merely hidden.

(function () {
    "use strict";

    var modal = document.getElementById("video-modal");
    var player = document.getElementById("video-modal-player");
    if (!modal || !player) return;

    // Remember the real URL, then take the iframe out of the document flow
    // so nothing loads until the user actually opens the modal.
    if (!player.dataset.src) {
        player.dataset.src = player.getAttribute("src") || "";
    }
    player.removeAttribute("src");

    var lastFocused = null;

    function openModal() {
        lastFocused = document.activeElement;

        // Re-attaching the src makes YouTube start from the beginning.
        player.setAttribute("src", player.dataset.src);

        modal.hidden = false;
        document.body.classList.add("video-modal-open");

        var closeBtn = modal.querySelector(".video-modal-close");
        if (closeBtn) closeBtn.focus();
    }

    function closeModal() {
        // Clearing src tears down the player and stops playback immediately.
        player.removeAttribute("src");

        modal.hidden = true;
        document.body.classList.remove("video-modal-open");

        if (lastFocused && typeof lastFocused.focus === "function") {
            lastFocused.focus();
        }
    }

    // Event delegation: one listener covers the open trigger, the close
    // button and the backdrop, however the markup is arranged.
    document.addEventListener("click", function (event) {
        if (event.target.closest("[data-video-modal-open]")) {
            event.preventDefault();
            openModal();
            return;
        }

        if (!modal.hidden && event.target.closest("[data-video-modal-close]")) {
            closeModal();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && !modal.hidden) {
            closeModal();
        }
    });
})();
