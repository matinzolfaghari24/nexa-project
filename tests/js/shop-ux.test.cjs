const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('jsdom');
const script = fs.readFileSync(require('node:path').resolve(__dirname, '../../static/js/shop-ux.js'), 'utf8');
const tick = () => new Promise(resolve => setTimeout(resolve, 30));
function setup(html, fetcher) {
 const dom = new JSDOM(`<main id="main-content">${html}</main>`, {url:'https://shop.example/checkout/',runScripts:'outside-only'});
 dom.window.fetch = fetcher;
 dom.window.eval(script);
 return dom.window;
}
function response(data, status=200) { return {redirected:false,status,ok:status<400,headers:{get:()=> 'application/json'},json:async()=>data}; }
const delivery=`<form data-step-form data-delivery-form><div class="ajax-form-errors"></div><input type="radio" name="delivery_method" value="post" checked><input type="radio" name="delivery_method" value="pickup"><div data-pickup-fields><div data-field="recipient"><input name="recipient"><div class="field-errors"></div></div><input name="phone"></div><button>ادامه</button><p class="inline-status"></p></form>`;
test('pickup fields hide and disable for shipping, show and require for pickup',()=>{
 const w=setup(delivery,()=>{}),d=w.document;
 assert.equal(d.querySelector('[data-pickup-fields]').hidden,true);
 assert.equal(d.querySelector('[name=phone]').disabled,true);
 d.querySelector('[value=pickup]').checked=true;
 d.querySelector('[value=pickup]').dispatchEvent(new w.Event('change',{bubbles:true}));
 assert.equal(d.querySelector('[data-pickup-fields]').hidden,false);
 assert.equal(d.querySelector('[name=phone]').required,true);
 w.close();
});
test('validation error stays inline without navigation and preserves entered data',async()=>{
 const w=setup(delivery,async()=>response({errors:{recipient:[{message:'نام لازم است'}]}},422)),d=w.document;
 d.querySelector('form').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true})); await tick();
 assert.equal(w.location.pathname,'/checkout/');
 assert.match(d.querySelector('.field-errors').textContent,/نام لازم است/);
 assert.equal(d.querySelector('button').disabled,false); w.close();
});
test('successful step replaces only main and updates URL without document reload',async()=>{
 const w=setup(delivery,async(url, options)=> options?.method==='POST'
  ?response({redirect:'/checkout/address/'})
  :{url:'https://shop.example/checkout/address/',ok:true,text:async()=>'<title>آدرس</title><main id="main-content"><h1>انتخاب آدرس</h1></main>'});
 const d=w.document;
 d.querySelector('form').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true})); await tick();
 assert.equal(w.location.pathname,'/checkout/address/');
 assert.equal(d.title,'آدرس'); assert.match(d.querySelector('h1').textContent,/آدرس/); w.close();
});
const cart=`<article data-cart-row><form data-quantity-form action="/cart/1/quantity/"><input name="quantity" value="2" data-saved="2"><button>ثبت</button><p class="inline-status"></p></form><span data-line-total>2000</span><form data-remove-cart action="/cart/remove/1/"><button>حذف</button></form></article><div data-cart-empty hidden></div><span data-cart-total>2000</span><a data-checkout-link href="/checkout/">ادامه</a>`;
test('quantity change uses server totals and restores controls',async()=>{
 let submitted;
 const w=setup(cart,async(url,options)=>{submitted=options.body.get('quantity');return response({quantity:3,line_total:3000,total:3000,count:1});}),d=w.document;
 d.querySelector('[name=quantity]').value='3';
 d.querySelector('[data-quantity-form]').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true})); await tick();
 assert.equal(submitted,'3'); assert.equal(d.querySelector('[data-cart-total]').textContent,Number(3000).toLocaleString('fa-IR'));
 assert.equal(d.querySelector('[name=quantity]').disabled,false); w.close();
});
test('quantity network error restores last saved quantity',async()=>{
 const w=setup(cart,async()=>{throw new TypeError('network');}),d=w.document;
 d.querySelector('[name=quantity]').value='7';
 d.querySelector('[data-quantity-form]').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true})); await tick();
 assert.equal(d.querySelector('[name=quantity]').value,'2');assert.match(d.querySelector('.inline-status').textContent,/ارتباط/); w.close();
});
test('removing final cart row reveals empty state and hides checkout link',async()=>{
 const w=setup(cart,async()=>response({total:0,count:0})),d=w.document;
 d.querySelector('[data-remove-cart]').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));await tick();
 assert.equal(d.querySelector('[data-cart-row]'),null);assert.equal(d.querySelector('[data-cart-empty]').hidden,false);assert.equal(d.querySelector('[data-checkout-link]').hidden,true);w.close();
});
test('repeated form submission does not send concurrent duplicate requests',async()=>{
 let count=0,finish;
 const w=setup(cart,()=>{count++;return new Promise(resolve=>{finish=()=>resolve(response({quantity:2,line_total:2000,total:2000,count:1}));});});
 const form=w.document.querySelector('[data-quantity-form]');
 form.dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));
 form.dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));
 assert.equal(count,1);finish();await tick();assert.equal(form.dataset.busy,'false');w.close();
});
test('when next step loading fails a normal continue link is provided',async()=>{
 const w=setup(delivery,async(url,options)=> options?.method==='POST'
  ?response({redirect:'/checkout/address/'}) : {ok:false,status:500});
 w.document.querySelector('form').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));await tick();
 assert.equal(w.location.pathname,'/checkout/');
 assert.equal(w.document.querySelector('.inline-status a').getAttribute('href'),'/checkout/address/');
 assert.equal(w.document.querySelector('button').disabled,false);w.close();
});
