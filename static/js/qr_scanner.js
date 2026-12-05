document.addEventListener("DOMContentLoaded", () => {
  const startBtn = document.getElementById("startQrCameraBtn");
  const stopBtn = document.getElementById("stopQrCameraBtn");
  const fileInput = document.getElementById("qrImageFileInput");
  const statusEl = document.getElementById("qrScanStatus");
  const readerId = "qrReaderContainer";

  if (!document.getElementById(readerId)) return;

  let html5QrCode = null;

  function setStatus(msg, isError = false) {
    if (!statusEl) return;
    statusEl.textContent = msg;
    statusEl.style.color = isError ? "#dc2626" : "#15803d";
  }

  function handleDecodedText(decodedText) {
    const cleaned = (decodedText || "").trim();
    if (!cleaned) return;
    setStatus(`QR Detected: ${cleaned} — Opening sapling details...`);

    // If QR encodes a URL to /saplings/<CODE>, navigate directly
    if (cleaned.includes("/saplings/")) {
      const parts = cleaned.split("/saplings/");
      const code = parts[parts.length - 1].split(/[?#]/)[0];
      if (code) {
        window.location.href = `/saplings/${encodeURIComponent(code)}`;
        return;
      }
    }
    // Otherwise treat decoded string as Sapling ID and redirect to lookup
    window.location.href = `/saplings/lookup?sapling_code=${encodeURIComponent(cleaned)}`;
  }

  if (startBtn) {
    startBtn.addEventListener("click", async () => {
      if (typeof Html5Qrcode === "undefined") {
        setStatus("QR scanner library unavailable offline. Use manual Sapling ID lookup below.", true);
        return;
      }
      try {
        html5QrCode = new Html5Qrcode(readerId);
        startBtn.disabled = true;
        if (stopBtn) stopBtn.disabled = false;
        setStatus("Starting camera...");
        await html5QrCode.start(
          { facingMode: "environment" },
          { fps: 10, qrbox: { width: 220, height: 220 } },
          (decodedText) => {
            html5QrCode.stop().catch(() => {});
            handleDecodedText(decodedText);
          },
          () => {}
        );
        setStatus("Camera active — point at a sapling QR label.");
      } catch (err) {
        startBtn.disabled = false;
        if (stopBtn) stopBtn.disabled = true;
        setStatus("Camera unavailable or permission denied. Try image upload or manual Sapling ID lookup.", true);
      }
    });
  }

  if (stopBtn) {
    stopBtn.addEventListener("click", async () => {
      if (html5QrCode) {
        await html5QrCode.stop().catch(() => {});
        html5QrCode.clear();
        html5QrCode = null;
      }
      if (startBtn) startBtn.disabled = false;
      stopBtn.disabled = true;
      setStatus("Camera stopped.");
    });
  }

  if (fileInput) {
    fileInput.addEventListener("change", async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      if (typeof Html5Qrcode === "undefined") {
        setStatus("QR library not loaded. Use manual ID lookup.", true);
        return;
      }
      try {
        const scanner = new Html5Qrcode(readerId);
        const result = await scanner.scanFile(file, true);
        handleDecodedText(result);
      } catch (err) {
        setStatus("Could not decode a QR code from the selected image.", true);
      }
    });
  }
});
