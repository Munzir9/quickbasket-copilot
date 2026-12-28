"use strict";

(function () {
  const SESSION_KEY = "qb_customer_session";

  function newChatId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return "chat-" + window.crypto.randomUUID();
    }
    return "chat-" + Date.now() + "-" + Math.random().toString(16).slice(2, 10);
  }

  const state = {
    token: null,
    customerId: "",
    customerName: "",
    chatId: newChatId(),
    inFlight: false,
    showingTickets: false,
  };

  const els = {
    sessionControls: document.getElementById("session-controls"),
    customerName: document.getElementById("customer-name"),
    myTicketsBtn: document.getElementById("my-tickets-btn"),
    newChatBtn: document.getElementById("new-chat-btn"),
    logoutBtn: document.getElementById("logout-btn"),
    loginView: document.getElementById("login-view"),
    loginForm: document.getElementById("login-form"),
    customerIdInput: document.getElementById("customer-id-input"),
    last4Input: document.getElementById("last4-input"),
    loginError: document.getElementById("login-error"),
    loginBtn: document.getElementById("login-btn"),
    chatView: document.getElementById("chat-view"),
    chatError: document.getElementById("chat-error"),
    messages: document.getElementById("messages"),
    typingIndicator: document.getElementById("typing-indicator"),
    chatForm: document.getElementById("chat-form"),
    talkPersonBtn: document.getElementById("talk-person-btn"),
    messageInput: document.getElementById("message-input"),
    sendBtn: document.getElementById("send-btn"),
    ticketsView: document.getElementById("tickets-view"),
    refreshTicketsBtn: document.getElementById("refresh-tickets-btn"),
    backToChatBtn: document.getElementById("back-to-chat-btn"),
    ticketsError: document.getElementById("tickets-error"),
    ticketsList: document.getElementById("tickets-list"),
  };

  function showAlert(el, message) {
    el.textContent = message;
    el.classList.remove("hidden");
  }

  function hideAlert(el) {
    el.textContent = "";
    el.classList.add("hidden");
  }

  function saveSession() {
    if (!state.token) {
      window.sessionStorage.removeItem(SESSION_KEY);
      return;
    }
    window.sessionStorage.setItem(
      SESSION_KEY,
      JSON.stringify({
        token: state.token,
        customerId: state.customerId,
        customerName: state.customerName,
      })
    );
  }

  function restoreSession() {
    try {
      const raw = window.sessionStorage.getItem(SESSION_KEY);
      if (!raw) return false;
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed.token === "string" && parsed.token) {
        state.token = parsed.token;
        state.customerId = String(parsed.customerId || "");
        state.customerName = String(parsed.customerName || parsed.customerId || "");
        return true;
      }
    } catch (_err) {
      window.sessionStorage.removeItem(SESSION_KEY);
    }
    return false;
  }

  function clearMessages() {
    els.messages.textContent = "";
    const empty = document.createElement("div");
    empty.className = "empty-chat";
    empty.textContent = "Ask about your orders, delivery, refunds, or help center policies.";
    els.messages.appendChild(empty);
  }

  function setBusy(busy) {
    state.inFlight = busy;
    els.sendBtn.disabled = busy;
    els.messageInput.disabled = busy;
    els.talkPersonBtn.disabled = busy;
    if (busy) {
      els.typingIndicator.classList.remove("hidden");
    } else {
      els.typingIndicator.classList.add("hidden");
    }
  }

  function renderScreen() {
    const loggedIn = Boolean(state.token);
    if (!loggedIn) {
      els.sessionControls.classList.add("hidden");
      els.chatView.classList.add("hidden");
      els.ticketsView.classList.add("hidden");
      els.loginView.classList.remove("hidden");
      return;
    }

    els.customerName.textContent = state.customerName || state.customerId;
    els.sessionControls.classList.remove("hidden");
    els.loginView.classList.add("hidden");

    if (state.showingTickets) {
      els.chatView.classList.add("hidden");
      els.ticketsView.classList.remove("hidden");
    } else {
      els.ticketsView.classList.add("hidden");
      els.chatView.classList.remove("hidden");
    }
  }

  function handleExpiredSession(reasonMessage) {
    state.token = null;
    state.customerId = "";
    state.customerName = "";
    state.showingTickets = false;
    state.chatId = newChatId();
    saveSession();
    clearMessages();
    els.ticketsList.textContent = "";
    hideAlert(els.chatError);
    hideAlert(els.ticketsError);
    if (reasonMessage) {
      showAlert(els.loginError, reasonMessage);
    } else {
      hideAlert(els.loginError);
    }
    renderScreen();
  }

  function appendMessage(role, text, sources, ticket) {
    const emptyNotice = els.messages.querySelector(".empty-chat");
    if (emptyNotice) {
      emptyNotice.remove();
    }

    const row = document.createElement("div");
    row.className = "message-row " + (role === "user" ? "message-user" : "message-assistant");

    const bubble = document.createElement("div");
    bubble.className = "bubble";

    const body = document.createElement("p");
    body.className = "bubble-text";
    body.textContent = text;
    bubble.appendChild(body);

    if (role === "assistant" && Array.isArray(sources) && sources.length > 0) {
      const srcWrap = document.createElement("div");
      srcWrap.className = "sources-box";

      const srcLabel = document.createElement("span");
      srcLabel.className = "sources-label";
      srcLabel.textContent = "Sources:";
      srcWrap.appendChild(srcLabel);

      const list = document.createElement("ul");
      list.className = "sources-list";
      for (const source of sources) {
        const item = document.createElement("li");
        item.textContent = String(source);
        list.appendChild(item);
      }
      srcWrap.appendChild(list);
      bubble.appendChild(srcWrap);
    }

    if (role === "assistant" && ticket && ticket.ticket_id) {
      const badge = document.createElement("div");
      badge.className = "ticket-badge";
      badge.textContent = "Ticket " + String(ticket.ticket_id) + " · " + String(ticket.status || "open");
      bubble.appendChild(badge);
    }

    row.appendChild(bubble);
    els.messages.appendChild(row);
    els.messages.scrollTop = els.messages.scrollHeight;
  }

  async function loginCustomer(event) {
    event.preventDefault();
    hideAlert(els.loginError);

    const customerId = els.customerIdInput.value.trim();
    const last4 = els.last4Input.value.trim();
    if (!customerId || !last4) {
      showAlert(els.loginError, "Please enter your customer ID and last 4 phone digits.");
      return;
    }

    els.loginBtn.disabled = true;
    try {
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ customer_id: customerId, last4: last4 }),
      });

      const data = await res.json().catch(function () {
        return {};
      });

      if (res.status === 429) {
        showAlert(
          els.loginError,
          (data && data.detail) || "Too many login attempts. Please wait a few minutes and try again."
        );
        return;
      }

      if (!res.ok) {
        showAlert(els.loginError, (data && data.detail) || "Wrong customer ID or digits.");
        return;
      }

      state.token = data.token;
      state.customerId = data.customer_id || customerId;
      state.customerName = data.name || state.customerId;
      state.chatId = newChatId();
      state.showingTickets = false;
      saveSession();
      clearMessages();
      els.last4Input.value = "";
      renderScreen();
      els.messageInput.focus();
    } catch (_err) {
      showAlert(els.loginError, "Could not reach the server. Please try again.");
    } finally {
      els.loginBtn.disabled = false;
    }
  }

  async function sendChatMessage(rawText) {
    const text = String(rawText || "").trim();
    if (!text || state.inFlight || !state.token) {
      return;
    }

    hideAlert(els.chatError);
    state.showingTickets = false;
    renderScreen();

    appendMessage("user", text, [], null);
    els.messageInput.value = "";
    setBusy(true);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: "Bearer " + state.token,
        },
        body: JSON.stringify({ chat_id: state.chatId, message: text }),
      });

      if (res.status === 401) {
        handleExpiredSession("Session expired. Please log in again.");
        return;
      }

      const data = await res.json().catch(function () {
        return {};
      });

      if (res.status === 429) {
        showAlert(
          els.chatError,
          (data && data.detail) || "Too many messages. Please wait a few minutes and try again."
        );
        return;
      }

      if (!res.ok) {
        showAlert(els.chatError, (data && data.detail) || "Something went wrong. Please try again.");
        return;
      }

      appendMessage(
        "assistant",
        String(data.reply || ""),
        Array.isArray(data.sources) ? data.sources : [],
        data.ticket || null
      );
    } catch (_err) {
      showAlert(els.chatError, "Network error while contacting QuickBasket. Please try again.");
    } finally {
      setBusy(false);
      if (state.token && !state.showingTickets) {
        els.messageInput.focus();
      }
    }
  }

  function renderTickets(tickets) {
    els.ticketsList.textContent = "";
    if (!Array.isArray(tickets) || tickets.length === 0) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "You have no tickets yet.";
      els.ticketsList.appendChild(empty);
      return;
    }

    for (const item of tickets) {
      const card = document.createElement("article");
      card.className = "ticket-card";

      const top = document.createElement("div");
      top.className = "ticket-card-top";

      const idEl = document.createElement("strong");
      idEl.textContent = String(item.ticket_id || "");
      top.appendChild(idEl);

      const statusEl = document.createElement("span");
      statusEl.className = "ticket-status";
      statusEl.textContent = String(item.status || "open");
      top.appendChild(statusEl);
      card.appendChild(top);

      if (item.order_id) {
        const orderEl = document.createElement("div");
        orderEl.className = "ticket-meta";
        orderEl.textContent = "Order: " + String(item.order_id);
        card.appendChild(orderEl);
      }

      const summaryEl = document.createElement("p");
      summaryEl.className = "ticket-summary";
      summaryEl.textContent = String(item.summary || "");
      card.appendChild(summaryEl);

      if (item.staff_reply) {
        const replyBox = document.createElement("div");
        replyBox.className = "staff-reply";

        const replyLabel = document.createElement("strong");
        replyLabel.textContent = "Staff reply: ";
        replyBox.appendChild(replyLabel);

        const replyText = document.createElement("span");
        replyText.textContent = String(item.staff_reply);
        replyBox.appendChild(replyText);

        card.appendChild(replyBox);
      }

      els.ticketsList.appendChild(card);
    }
  }

  async function loadMyTickets() {
    if (!state.token) {
      handleExpiredSession("Please log in to view your tickets.");
      return;
    }

    state.showingTickets = true;
    hideAlert(els.ticketsError);
    renderScreen();

    try {
      const res = await fetch("/api/tickets", {
        method: "GET",
        headers: { Authorization: "Bearer " + state.token },
      });

      if (res.status === 401) {
        handleExpiredSession("Session expired. Please log in again.");
        return;
      }

      const data = await res.json().catch(function () {
        return {};
      });

      if (!res.ok) {
        showAlert(els.ticketsError, (data && data.detail) || "Could not load your tickets.");
        return;
      }

      renderTickets(data.tickets || []);
    } catch (_err) {
      showAlert(els.ticketsError, "Network error while loading tickets.");
    }
  }

  function startNewChat() {
    if (state.inFlight) return;
    state.chatId = newChatId();
    state.showingTickets = false;
    hideAlert(els.chatError);
    clearMessages();
    renderScreen();
    els.messageInput.focus();
  }

  async function logoutCustomer() {
    const token = state.token;
    if (token) {
      try {
        await fetch("/api/logout", {
          method: "POST",
          headers: { Authorization: "Bearer " + token },
        });
      } catch (_err) {
        // Always clear local session even if the network call fails.
      }
    }
    handleExpiredSession("");
  }

  els.loginForm.addEventListener("submit", loginCustomer);
  els.chatForm.addEventListener("submit", function (event) {
    event.preventDefault();
    sendChatMessage(els.messageInput.value);
  });
  els.talkPersonBtn.addEventListener("click", function () {
    sendChatMessage("Talk to a person");
  });
  els.myTicketsBtn.addEventListener("click", loadMyTickets);
  els.refreshTicketsBtn.addEventListener("click", loadMyTickets);
  els.backToChatBtn.addEventListener("click", function () {
    state.showingTickets = false;
    renderScreen();
    els.messageInput.focus();
  });
  els.newChatBtn.addEventListener("click", startNewChat);
  els.logoutBtn.addEventListener("click", logoutCustomer);

  restoreSession();
  renderScreen();
})();
