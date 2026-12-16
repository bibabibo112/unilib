"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const paymentSource = fs.readFileSync(
  path.join(__dirname, "..", "frontend", "web", "payment.js"),
  "utf8"
);

function createHarness() {
  const elements = new Map();
  const alerts = [];
  const timers = [];
  const appended = [];
  const qrRequests = [];
  let ready;

  class Element {
    constructor(id) {
      this.id = id;
      this.value = "";
      this.textContent = id.startsWith("s_") ? "-" : "";
      this.src = "";
      this.handlers = {};
      this.classes = new Set(id === "qrBox" || id === "payment_success_image" ? ["hide"] : []);
      this.classList = {
        add: (value) => this.classes.add(value),
        remove: (value) => this.classes.delete(value),
        contains: (value) => this.classes.has(value),
      };
    }

    addEventListener(event, callback) {
      this.handlers[event] = callback;
    }
  }

  for (const id of [
    "user_name",
    "amount",
    "method",
    "qrBox",
    "qrImg",
    "s_name",
    "s_amount",
    "s_method",
    "s_time",
    "payment_success_image",
    "createQRBtn",
    "confirmPaymentBtn",
  ]) {
    elements.set(id, new Element(id));
  }

  const document = {
    addEventListener(event, callback) {
      if (event === "DOMContentLoaded") ready = callback;
    },
    getElementById(id) {
      return elements.get(id);
    },
    createElement(tag) {
      return {
        tag,
        className: "",
        innerHTML: "",
        removed: false,
        remove() {
          this.removed = true;
        },
      };
    },
    body: {
      appendChild(element) {
        appended.push(element);
      },
    },
  };

  const context = {
    document,
    alert: (message) => alerts.push(message),
    QRCode: {
      toDataURL: (value) => {
        qrRequests.push(value);
        return Promise.resolve("data:image/png;base64,test");
      },
    },
    setTimeout: (callback, delay) => {
      timers.push({ callback, delay });
      return timers.length;
    },
    window: { location: { href: "" } },
    Date,
    Promise,
  };

  vm.runInNewContext(paymentSource, context, { filename: "payment.js" });
  ready();

  return {
    elements,
    alerts,
    timers,
    appended,
    qrRequests,
    window: context.window,
    async click(id) {
      assert.equal(typeof elements.get(id).handlers.click, "function", `${id} has a click handler`);
      elements.get(id).handlers.click();
      await Promise.resolve();
    },
  };
}

const cases = [];

async function check(id, expected, run) {
  try {
    const actual = await run();
    cases.push({ id, passed: true, expected, actual });
  } catch (error) {
    cases.push({
      id,
      passed: false,
      expected,
      actual: error.message,
    });
  }
}

async function runCases() {
  await check("WB_PAY_01", "correct thousands formatting", () => {
    const formatNumberSource = paymentSource.split(
      'document.addEventListener("DOMContentLoaded"'
    )[0];
    const formatNumber = vm.runInNewContext(`${formatNumberSource}\nformatNumber`);
    const values = [999, 50000, 1234567].map((value) => formatNumber(value));
    assert.deepEqual(values, ["999", "50.000", "1.234.567"]);
    return values;
  });

  await check("WB_PAY_02", "valid QR and normalized summary", async () => {
    const h = createHarness();
    h.elements.get("user_name").value = " nguyễn đắc minh ";
    h.elements.get("amount").value = "50000";
    h.elements.get("method").value = "Momo";
    await h.click("createQRBtn");
    assert.equal(h.qrRequests[0], "PAYMENT|NAME=Nguyễn Đắc Minh|AMOUNT=50000|METHOD=Momo");
    assert.equal(h.elements.get("s_amount").textContent, "50.000");
    assert.equal(h.elements.get("qrBox").classList.contains("hide"), false);
    assert.equal(h.elements.get("payment_success_image").classList.contains("hide"), true);
    assert.deepEqual(h.alerts, []);
    return { qrData: h.qrRequests[0], amount: h.elements.get("s_amount").textContent };
  });

  const invalidCases = [
    ["WB_PAY_03", "", "50000", "empty name"],
    ["WB_PAY_04", "An", "", "empty amount"],
    ["WB_PAY_05", "An", "abc", "non-numeric amount"],
    ["WB_PAY_06", "An", "0", "zero amount"],
    ["WB_PAY_07", "An", "-50000", "negative amount"],
    ["WB_PAY_08", " ", " ", "whitespace-only inputs"],
  ];
  for (const [id, name, amount, description] of invalidCases) {
    await check(id, `${description} is rejected without creating a QR`, async () => {
      const h = createHarness();
      h.elements.get("user_name").value = name;
      h.elements.get("amount").value = amount;
      await h.click("createQRBtn");
      assert.equal(h.qrRequests.length, 0);
      assert.equal(h.alerts.length, 1);
      return { alert: h.alerts[0], qrCount: h.qrRequests.length };
    });
  }

  await check("WB_PAY_09", "amount below 10000 is rejected", async () => {
    const h = createHarness();
    h.elements.get("user_name").value = "An";
    h.elements.get("amount").value = "9999";
    await h.click("createQRBtn");
    assert.equal(h.qrRequests.length, 0);
    assert.equal(h.alerts.length, 1);
    return { alerts: h.alerts, qrCount: h.qrRequests.length };
  });

  await check("WB_PAY_10", "amount above 5000000 is rejected", async () => {
    const h = createHarness();
    h.elements.get("user_name").value = "An";
    h.elements.get("amount").value = "5000001";
    await h.click("createQRBtn");
    assert.equal(h.qrRequests.length, 0);
    assert.equal(h.alerts.length, 1);
    return { alerts: h.alerts, qrCount: h.qrRequests.length };
  });

  await check("WB_PAY_11", "decimal amount is rejected or formatted accurately", async () => {
    const h = createHarness();
    h.elements.get("user_name").value = "An";
    h.elements.get("amount").value = "50000.5";
    await h.click("createQRBtn");
    const display = h.elements.get("s_amount").textContent;
    assert.ok(
      h.qrRequests.length === 0 || display === "50.000,5",
      `decimal accepted with incorrect summary "${display}"`
    );
    return { display, rejected: h.qrRequests.length === 0 };
  });

  await check("WB_PAY_12", "scientific and hexadecimal notation are rejected", async () => {
    const actual = [];
    for (const amount of ["1e3", "0x10"]) {
      const h = createHarness();
      h.elements.get("user_name").value = "An";
      h.elements.get("amount").value = amount;
      await h.click("createQRBtn");
      actual.push({ amount, created: h.qrRequests.length > 0 });
    }
    assert.deepEqual(actual.map((item) => item.created), [false, false]);
    return actual;
  });

  await check("WB_PAY_13", "untrusted name is inserted as text, not HTML", async () => {
    const h = createHarness();
    const name = "<img src=x onerror=alert(1)>";
    h.elements.get("user_name").value = name;
    h.elements.get("amount").value = "50000";
    await h.click("createQRBtn");
    const displayed = h.elements.get("s_name");
    assert.equal(displayed.textContent, "<img Src=x Onerror=alert(1)>");
    assert.equal(displayed.innerHTML, undefined);
    return { textContent: displayed.textContent, innerHTML: displayed.innerHTML };
  });

  await check("WB_PAY_14", "confirm without a transaction is rejected", async () => {
    const h = createHarness();
    await h.click("confirmPaymentBtn");
    assert.deepEqual(h.alerts, ["Bạn chưa tạo giao dịch!"]);
    assert.equal(h.appended.length, 0);
    assert.equal(h.elements.get("payment_success_image").classList.contains("hide"), true);
    return { alerts: h.alerts, popups: h.appended.length };
  });

  await check("WB_PAY_15", "successful confirmation shows popup then redirects", async () => {
    const h = createHarness();
    h.elements.get("user_name").value = "An";
    h.elements.get("amount").value = "50000";
    await h.click("createQRBtn");
    await h.click("confirmPaymentBtn");
    assert.equal(h.elements.get("payment_success_image").classList.contains("hide"), false);
    assert.equal(h.appended.length, 1);
    assert.equal(h.timers[0].delay, 3800);
    h.timers[0].callback();
    assert.equal(h.appended[0].removed, true);
    assert.equal(h.window.location.href, "index.html");
    return { popupCount: h.appended.length, delay: h.timers[0].delay, redirect: h.window.location.href };
  });

  await check("WB_PAY_16", "repeated confirmation creates only one popup and timer", async () => {
    const h = createHarness();
    h.elements.get("user_name").value = "An";
    h.elements.get("amount").value = "50000";
    await h.click("createQRBtn");
    await h.click("confirmPaymentBtn");
    await h.click("confirmPaymentBtn");
    await h.click("confirmPaymentBtn");
    assert.equal(h.appended.length, 1);
    assert.equal(h.timers.length, 1);
    return { popups: h.appended.length, timers: h.timers.length };
  });
}

runCases()
  .then(() => {
    const passed = cases.filter((test) => test.passed).length;
    process.stdout.write(
      JSON.stringify({ use_case: "UC09", total: cases.length, passed, failed: cases.length - passed, cases })
    );
    if (passed !== cases.length) process.exitCode = 1;
  })
  .catch((error) => {
    process.stderr.write(`${error.stack || error}\n`);
    process.exitCode = 2;
  });
