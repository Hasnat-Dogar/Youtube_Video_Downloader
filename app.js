function toggleResolution() {
    const format = document.getElementById("format").value;
    const resGroup = document.getElementById("resolutionGroup");
    // Hide resolution picker if MP3 (value "1") is selected
    resGroup.style.display = (format === "1") ? "none" : "block";
}

document.getElementById("downloadForm").addEventListener("submit", async function(e) {
    e.preventDefault();
    
    const url = document.getElementById("url").value.trim();
    const fmt_choice = document.getElementById("format").value;
    const res_choice = document.getElementById("resolution").value;
    const submitBtn = document.getElementById("submitBtn");
    const statusBox = document.getElementById("statusMessage");

    // Reset status box
    statusBox.className = "message";
    statusBox.style.display = "none";

    // Disable button and show spinner
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="loading-spinner"></span> Processing...';

    try {
        const response = await fetch("/download", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, fmt_choice, res_choice })
        });

        const data = await response.json();

        if (response.ok && data.success) {
            statusBox.className = "message success";
            statusBox.innerText = data.message;
        } else {
            statusBox.className = "message error";
            statusBox.innerText = data.error || "Download failed.";
        }
    } catch (err) {
        statusBox.className = "message error";
        statusBox.innerText = "Network error: Could not connect to Flask server.";
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerText = "Download";
    }
});