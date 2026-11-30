for (const opener of document.querySelectorAll("[data-dialog]")) {
  const dialog = document.getElementById(opener.dataset.dialog);
  opener.addEventListener("click", event => {
    // The fallback link still works if native dialogs are unavailable.
    if (!dialog.open && typeof dialog.showModal === "function") {
      event.preventDefault();
      dialog.showModal();
    }
  });
  dialog.addEventListener("close", () => opener.focus());
}

document.addEventListener("keydown", event => {
  const help = document.querySelector('[data-dialog="help"]');
  if (help && event.altKey && event.shiftKey && !event.ctrlKey && !event.metaKey && event.code === "KeyP") {
    event.preventDefault();
    help.focus();
    help.click();
  }
});
