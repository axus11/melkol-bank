document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll('input[pattern="[0-9]{4}"]').forEach((input) => {
    input.addEventListener("input", () => {
      input.value = input.value.replace(/\D/g, "").slice(0, 4);
    });
  });
  document.querySelectorAll('input[pattern="[0-9]{10}"]').forEach((input) => {
    input.addEventListener("input", () => {
      input.value = input.value.replace(/\D/g, "").slice(0, 10);
    });
  });
});
