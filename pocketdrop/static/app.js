/* PocketDrop front-end logic. */
(function () {
  "use strict";

  // ---- login autofill from ?pin= in QR URL ----
  if (window.__autoprefill) {
    try {
      var pinEl = document.getElementById("pin");
      if (pinEl && window.__autoprefill) {
        pinEl.value = window.__autoprefill;
        document.getElementById("login-form").addEventListener("submit", function (e) {
          var p = pinEl.value.trim();
          if (!p) { e.preventDefault(); return; }
        });
      }
    } catch (_) { /* ignore */ }
  }

  var hasMain = !!document.getElementById("file-list");

  if (!hasMain) return; // we're on the login page

  // ---- helpers ----
  function el(id) { return document.getElementById(id); }
  function fmtSize(n) {
    if (n < 1024) return n + " B";
    if (n < 1048576) return (n / 1024).toFixed(1) + " KB";
    if (n < 1073741824) return (n / 1048576).toFixed(1) + " MB";
    return (n / 1073741824).toFixed(2) + " GB";
  }
  function fmtTime(ts) {
    var d = new Date(ts * 1000);
    return d.toLocaleDateString() + " " + d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  function toast(el2, msg) {
    el2.textContent = msg;
    clearTimeout(el2.__t);
    el2.__t = setTimeout(function () { el2.textContent = ""; }, 2500);
  }
  async function jf(res) {
    if (!res.ok) throw new Error((await res.json().catch(function () { return {}; })).error || res.status);
    return res.json();
  }

  // ---- status / url / pin ----
  var urlEl = el("url"), pinEl = el("pin"), countEl = el("file-count");
  fetch("/api/status").then(jf).then(function (s) {
    urlEl.textContent = s.url;
    pinEl.textContent = s.pin;
  }).catch(function () { urlEl.textContent = "offline"; });

  // ---- clipboard ----
  var textarea = el("clipboard"), toastEl = el("clip-toast");
  el("clip-push").addEventListener("click", function () {
    fetch("/api/clipboard", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: textarea.value })
    }).then(function (r) {
      if (!r.ok) throw new Error("push failed");
      toast(toastEl, "✓ pushed");
    }).catch(function (e) { toast(toastEl, "✕ " + e.message); });
  });
  el("clip-pull").addEventListener("click", function () {
    fetch("/api/clipboard").then(jf).then(function (d) {
      textarea.value = d.text;
      toast(toastEl, "✓ pulled");
    }).catch(function (e) { toast(toastEl, "✕ " + e.message); });
  });

  // ---- files ----
  var list = el("file-list"), fileInput = el("file-input"), upBtn = el("upload-btn"),
      emptyHint = el("empty-hint"), refreshBtn = el("refresh"), uploadForm = el("upload-form");

  function render(files) {
    list.innerHTML = "";
    countEl.textContent = files.length;
    emptyHint.classList.toggle("show", files.length === 0);
    files.forEach(function (f) {
      var li = document.createElement("li");
      var ico = f.name.match(/\.(png|jpe?g|gif|webp|bmp|svg)$/i) ? "🖼️"
              : f.name.match(/\.(mp4|mov|webm|mkv)$/i) ? "🎬"
              : f.name.match(/\.(mp3|wav|ogg|m4a)$/i) ? "🎵"
              : f.name.match(/\.(zip|tar|gz|7z|rar)$/i) ? "🗜️"
              : "📄";

      var icoEl = document.createElement("span"); icoEl.className = "file-ico"; icoEl.textContent = ico;
      var nameEl = document.createElement("span"); nameEl.className = "file-name"; nameEl.textContent = f.name;
      nameEl.title = f.name;
      var metaEl = document.createElement("span"); metaEl.className = "file-meta";
      metaEl.textContent = fmtSize(f.size);
      metaEl.title = fmtTime(f.mtime);

      var dl = document.createElement("button"); dl.className = "icon-btn"; dl.textContent = "⬇";
      dl.title = "Download";
      dl.addEventListener("click", function () { window.location = "/api/files/" + encodeURIComponent(f.name); });

      var del = document.createElement("button"); del.className = "icon-btn danger"; del.textContent = "🗑";
      del.title = "Delete";
      del.addEventListener("click", function () {
        if (!confirm("Delete " + f.name + "?")) return;
        fetch("/api/files/" + encodeURIComponent(f.name), { method: "DELETE" }).then(function (r) {
          if (!r.ok) throw new Error("delete failed");
          render(files.filter(function (x) { return x.name !== f.name; }));
        }).catch(function () { alert("Delete failed"); });
      });

      li.appendChild(icoEl); li.appendChild(nameEl); li.appendChild(metaEl); li.appendChild(dl); li.appendChild(del);
      list.appendChild(li);
    });
  }

  function refresh() {
    fetch("/api/files").then(jf).then(function (d) { render(d.files); })
      .catch(function () { /* session expired */ window.location.reload(); });
  }
  refresh();
  refreshBtn.addEventListener("click", refresh);

  fileInput.addEventListener("change", function () { upBtn.disabled = fileInput.files.length === 0; });
  uploadForm.addEventListener("submit", function (e) {
    e.preventDefault();
    if (!fileInput.files.length) return;
    upBtn.disabled = true;

    var total = fileInput.files.length, done = 0;
    var prog = document.createElement("div"); prog.className = "progress";
    prog.innerHTML = "<span></span>";
    uploadForm.appendChild(prog);
    var bar = prog.firstChild;

    (function next(i) {
      if (i >= total) {
        prog.remove();
        fileInput.value = "";
        upBtn.disabled = true;
        refresh();
        return;
      }
      var fd = new FormData();
      fd.append("file", fileInput.files[i]);
      var xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/upload");
      xhr.upload.onprogress = function (ev) {
        if (ev.lengthComputable) bar.style.width = ((done + ev.loaded / ev.total) / total * 100) + "%";
      };
      xhr.onload = function () {
        if (xhr.status >= 400) { prog.remove(); alert("Upload failed: " + xhr.status); return; }
        done++;
        bar.style.width = (done / total * 100) + "%";
        next(i + 1);
      };
      xhr.onerror = function () { prog.remove(); alert("Network error during upload"); };
      xhr.send(fd);
    })(0);
  });

  // ---- logout ----
  var logout = el("logout");
  if (logout) logout.addEventListener("click", function () {
    fetch("/logout", { method: "POST" }).finally(function () { window.location = "/"; });
  });

  // ---- pull PIN from QR URL query to display on this page? host sees it in terminal anyway ----
})();
