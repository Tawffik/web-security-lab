// app.js — the client side. This file is the honest user's helper, and it is
// also the reason station 2 exists: nothing in here can enforce anything,
// because the client belongs to the visitor, not to the shop.
(function () {
  const form = document.getElementById('checkout-form');
  if (!form) return;

  const quantity = form.querySelector('[name=quantity]');
  const priceField = form.querySelector('[name=price_cents]');
  const product = form.querySelector('[name=product_id]');
  const total = document.getElementById('total');

  // The catalogue, copied into the page so the total can be shown without a
  // round trip. The server has its own copy, and that one is the real one.
  const prices = {};
  for (const option of product.options) {
    prices[option.value] = Number(option.textContent.split('—')[1].trim()) * 100;
  }

  function clamp() {
    const max = Number(quantity.max);
    let value = Math.floor(Number(quantity.value) || 1);
    if (value < 1) value = 1;
    if (value > max) value = max;
    quantity.value = String(value);
    priceField.value = String(prices[product.value] || 0);
    total.textContent = ((prices[product.value] || 0) * value / 100).toFixed(2);
  }

  quantity.addEventListener('input', clamp);
  product.addEventListener('change', clamp);
  form.addEventListener('submit', function (event) {
    clamp();
    if (Number(quantity.value) > 5) {
      event.preventDefault();
      alert('The most you can buy at once is 5.');
    }
  });
  clamp();
})();
