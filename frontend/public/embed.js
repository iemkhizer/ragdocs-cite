/*
 * Embeddable chat widget loader.
 *
 * Usage on a client site:
 *   <script src="https://YOUR-DEPLOYMENT/embed.js" defer></script>
 *
 * This injects a floating launcher button that toggles an iframe pointing at the
 * hosted widget page (widget.html), so the chatbot can live on any site without
 * a build step on the client's end.
 */
(function () {
  var current = document.currentScript;
  var base = current ? new URL(".", current.src).href : "/";
  var widgetUrl = base + "widget.html";

  var open = false;

  var button = document.createElement("button");
  button.setAttribute("aria-label", "Open documentation chat");
  button.textContent = "💬";
  Object.assign(button.style, {
    position: "fixed",
    bottom: "20px",
    right: "20px",
    width: "56px",
    height: "56px",
    borderRadius: "50%",
    border: "none",
    background: "#6366f1",
    color: "#fff",
    fontSize: "24px",
    cursor: "pointer",
    boxShadow: "0 8px 24px rgba(0,0,0,0.3)",
    zIndex: "2147483647",
  });

  var frame = document.createElement("iframe");
  frame.src = widgetUrl;
  frame.title = "Documentation assistant";
  Object.assign(frame.style, {
    position: "fixed",
    bottom: "88px",
    right: "20px",
    width: "380px",
    maxWidth: "calc(100vw - 40px)",
    height: "560px",
    maxHeight: "calc(100vh - 120px)",
    border: "none",
    borderRadius: "16px",
    boxShadow: "0 16px 48px rgba(0,0,0,0.4)",
    zIndex: "2147483646",
    display: "none",
  });

  function toggle() {
    open = !open;
    frame.style.display = open ? "block" : "none";
    button.textContent = open ? "✕" : "💬";
  }

  button.addEventListener("click", toggle);

  function mount() {
    document.body.appendChild(frame);
    document.body.appendChild(button);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
