/* ── Customer Simulator — client-side JS ── */

document.addEventListener("DOMContentLoaded", () => {
  initDifficultyCards();
  initFileUpload();
  initSetupForm();
  scrollChatToBottom();
});

/* ── Loading overlay on setup form submit ── */
function initSetupForm() {
  const form = document.getElementById("setup-form");
  if (!form) return;
  form.addEventListener("submit", () => {
    const overlay = document.getElementById("loading-overlay");
    if (overlay) overlay.style.display = "flex";
  });
}

/* ── Difficulty card selection ── */
function initDifficultyCards() {
  document.querySelectorAll(".diff-card").forEach((card) => {
    card.addEventListener("click", () => {
      // Unselect all
      document
        .querySelectorAll(".diff-card")
        .forEach((c) => c.classList.remove("selected"));
      // Select clicked
      card.classList.add("selected");
      // Check the hidden radio
      const radio = card.querySelector('input[type="radio"]');
      if (radio) radio.checked = true;

      // Swap persona images to match selected difficulty
      const diff = radio ? radio.value : "medium";
      document
        .querySelectorAll(".persona-avatar[data-img-" + diff + "]")
        .forEach((img) => {
          const url = img.getAttribute("data-img-" + diff);
          if (url) img.src = url;
        });
    });
  });
}

/* ── File upload display ── */
function initFileUpload() {
  const input = document.getElementById("file-input");
  const list = document.getElementById("file-list");
  if (!input || !list) return;

  input.addEventListener("change", () => {
    list.innerHTML = "";
    Array.from(input.files).forEach((f) => {
      const span = document.createElement("span");
      span.textContent = f.name;
      list.appendChild(span);
    });
  });
}

/* ── Chat helpers ── */
function scrollChatToBottom() {
  const container = document.getElementById("chat-messages");
  if (container) {
    container.scrollTop = container.scrollHeight;
  }
}

/* Show user message + typing indicator immediately on form submit */
function onChatSubmit(form) {
  const input = form.querySelector('textarea[name="message"]');
  const text = input.value.trim();
  if (!text) return false;

  const container = document.getElementById("chat-messages");

  // Append user message
  const userMsg = document.createElement("div");
  userMsg.className = "chat-message csa-message";
  userMsg.innerHTML = `
        <div class="chat-avatar csa-avatar"></div>
        <div class="chat-bubble">${escapeHtml(text)}</div>
    `;
  container.appendChild(userMsg);

  // Append typing indicator
  const typing = document.createElement("div");
  typing.className = "chat-message customer-message";
  typing.id = "typing-indicator";
  typing.innerHTML = `
        <div class="chat-avatar" id="typing-avatar"></div>
        <div class="chat-bubble">
            <div class="typing-indicator">
                <div class="dot"></div>
                <div class="dot"></div>
                <div class="dot"></div>
            </div>
        </div>
    `;
  // Copy the customer avatar
  const firstCustomerAvatar = container.querySelector(
    ".customer-message .chat-avatar",
  );
  if (firstCustomerAvatar) {
    typing.querySelector("#typing-avatar").innerHTML =
      firstCustomerAvatar.innerHTML;
  }
  container.appendChild(typing);
  scrollChatToBottom();

  // Lock input while waiting (clear happens after HTMX reads the value — see htmx:configRequest)
  input.readOnly = true;
  form.querySelector('button[type="submit"]').disabled = true;

  return true;
}

/* Clear the input text right after HTMX has captured form values */
document.addEventListener("htmx:configRequest", (evt) => {
  const input = document.querySelector(
    '.chat-input-area textarea[name="message"]',
  );
  if (input) {
    input.value = "";
    input.style.height = "auto";
  }
});

/* After HTMX swap, clean up */
document.addEventListener("htmx:afterSwap", (evt) => {
  // Remove typing indicator if present
  const typing = document.getElementById("typing-indicator");
  if (typing) typing.remove();

  // Re-enable input
  const input = document.querySelector(
    '.chat-input-area textarea[name="message"]',
  );
  const btn = document.querySelector('.chat-input-area button[type="submit"]');
  if (input) {
    input.readOnly = false;
    input.value = "";
    input.style.height = "auto";
    input.focus();
  }
  if (btn) btn.disabled = false;

  scrollChatToBottom();

  // Re-init chart if on assessment page
  if (typeof renderTrustChart === "function") renderTrustChart();
});

/* After HTMX settles (OOB swaps done) */
document.addEventListener("htmx:afterSettle", () => {
  scrollChatToBottom();
});

/* Handle HTMX errors — clean up typing indicator and re-enable input */
document.addEventListener("htmx:responseError", cleanupOnError);
document.addEventListener("htmx:sendError", cleanupOnError);

function cleanupOnError(evt) {
  const typing = document.getElementById("typing-indicator");
  if (typing) typing.remove();

  const input = document.querySelector(
    '.chat-input-area textarea[name="message"]',
  );
  const btn = document.querySelector('.chat-input-area button[type="submit"]');
  if (input) {
    input.readOnly = false;
    input.focus();
  }
  if (btn) btn.disabled = false;

  const container = document.getElementById("chat-messages");
  if (container) {
    const errDiv = document.createElement("div");
    errDiv.className = "chat-message customer-message";
    errDiv.innerHTML =
      '<div class="chat-bubble" style="color:#C43501;">⚠️ Network error — please try again.</div>';
    container.appendChild(errDiv);
    scrollChatToBottom();
  }
}

/* ── Utility ── */
function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

/* ── Assessment loading overlay ── */
document.addEventListener("click", (e) => {
  const link = e.target.closest(".assess-link");
  if (!link) return;
  const overlay = document.getElementById("loading-overlay");
  if (overlay) overlay.style.display = "flex";
});
