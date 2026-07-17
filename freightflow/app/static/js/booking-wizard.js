(()=>{
  const form=document.getElementById('bookingWizard'); if(!form)return;
  let step=1,draftTimer=null,draftId=document.getElementById('draftId').value||null; const max=4;
  const initial=window.BOOKING_INITIAL_DATA||{};
  const panes=[...document.querySelectorAll('.wizard-pane')],steps=[...document.querySelectorAll('.wizard-step')];
  const back=document.getElementById('wizardBack'),next=document.getElementById('wizardNext'),itemsWrap=document.getElementById('cargoItems');
  const money=n=>Math.round(Number(n)||0).toLocaleString();
  const esc=s=>String(s??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
  function itemTemplate(item={}){return `<article class="cargo-line-card"><header><div><span class="line-number">Cargo item</span><strong>${esc(item.description||'New cargo line')}</strong></div><button type="button" class="icon-button remove-cargo" aria-label="Remove cargo item">×</button></header><div class="form-grid"><div class="field"><label>Cargo type</label><select data-field="cargo_type">${['General Freight','Pallets','Container','Refrigerated','Machinery','Steel','Dangerous Goods','Vehicles','Other'].map(v=>`<option ${item.cargo_type===v?'selected':''}>${v}</option>`).join('')}</select></div><div class="field"><label>Packaging</label><select data-field="packaging_type">${['Pallets','Boxes','Crates','Loose','Container','Other'].map(v=>`<option ${item.packaging_type===v?'selected':''}>${v}</option>`).join('')}</select></div><div class="field full"><label>Description</label><input data-field="description" value="${esc(item.description||'')}" required placeholder="Describe this cargo line"></div><div class="field"><label>Quantity</label><input type="number" min="1" data-field="quantity" value="${item.quantity||1}" required></div><div class="field"><label>Length per unit (cm)</label><input type="number" min="0.1" step="0.1" data-field="length_cm" value="${item.length_cm||120}" required></div><div class="field"><label>Width per unit (cm)</label><input type="number" min="0.1" step="0.1" data-field="width_cm" value="${item.width_cm||100}" required></div><div class="field"><label>Height per unit (cm)</label><input type="number" min="0.1" step="0.1" data-field="height_cm" value="${item.height_cm||100}" required></div><div class="field"><label>Total actual weight (kg)</label><input type="number" min="0.1" step="0.1" data-field="actual_weight_kg" value="${item.actual_weight_kg||1000}" required></div></div><div class="cargo-flags"><label><input type="checkbox" data-field="stackable" ${item.stackable?'checked':''}> Stackable</label><label><input type="checkbox" data-field="fragile" ${item.fragile?'checked':''}> Fragile</label><label><input type="checkbox" data-field="dangerous_goods" ${item.dangerous_goods?'checked':''}> Dangerous goods</label></div><div class="line-metrics"><span>Volume <b data-metric="volume">0 m³</b></span><span>Volumetric <b data-metric="volumetric">0 kg</b></span><span>Chargeable <b data-metric="chargeable">0 kg</b></span></div></article>`}
  function addItem(item={}){itemsWrap.insertAdjacentHTML('beforeend',itemTemplate(item));bindItems();calc();}
  function readItems(){return [...itemsWrap.querySelectorAll('.cargo-line-card')].map(card=>{const o={};card.querySelectorAll('[data-field]').forEach(el=>o[el.dataset.field]=el.type==='checkbox'?el.checked:el.value);return o})}
  function bindItems(){itemsWrap.querySelectorAll('input,select').forEach(x=>{x.oninput=()=>{calc();queueSave()}});itemsWrap.querySelectorAll('.remove-cargo').forEach(b=>b.onclick=()=>{if(itemsWrap.children.length===1)return alert('At least one cargo item is required.');b.closest('.cargo-line-card').remove();calc();queueSave()})}
  document.getElementById('addCargoItem').onclick=()=>{addItem({});queueSave()};
  function calc(){let actual=0,volume=0,volumetric=0;const rows=[];readItems().forEach((i,idx)=>{const q=+i.quantity||0,lc=+i.length_cm||0,wc=+i.width_cm||0,hc=+i.height_cm||0,a=+i.actual_weight_kg||0,v=q*lc*wc*hc/1e6,vol=q*lc*wc*hc/4000,ch=Math.max(a,vol);actual+=a;volume+=v;volumetric+=vol;const card=itemsWrap.children[idx];if(card){card.querySelector('[data-metric=volume]').textContent=v.toFixed(2)+' m³';card.querySelector('[data-metric=volumetric]').textContent=money(vol)+' kg';card.querySelector('[data-metric=chargeable]').textContent=money(ch)+' kg';card.querySelector('header strong').textContent=i.description||`Cargo item ${idx+1}`;}rows.push({...i,volume_m3:v,volumetric_weight_kg:vol,chargeable_weight_kg:ch})});const chargeable=Math.max(actual,volumetric);let eq='8-Ton Rigid';const types=rows.map(x=>x.cargo_type||'');if(rows.some(x=>x.dangerous_goods)||types.includes('Dangerous Goods')){}if(types.includes('Refrigerated')||form.refrigerated?.checked)eq='Horse + Refrigerated Trailer';else if(types.includes('Container'))eq='Horse + Skeletal Trailer';else if(types.some(x=>['Machinery','Steel','Vehicles'].includes(x)))eq=chargeable>18000?'Horse + Lowbed / Flatbed':'Flatbed Rigid';else if(chargeable>18000||volume>60)eq='Horse + Superlink';else if(chargeable>8000||volume>35)eq='Horse + Tautliner';calcVolume.textContent=volume.toFixed(2)+' m³';calcActual.textContent=money(actual)+' kg';calcVolumetric.textContent=money(volumetric)+' kg';calcChargeable.textContent=money(chargeable)+' kg';calcEquipment.textContent=eq;reviewWeight.textContent=calcChargeable.textContent;reviewEquipment.textContent=eq;document.getElementById('cargoItemsJson').value=JSON.stringify(rows);document.getElementById('dangerousGoodsPanel').hidden=!rows.some(x=>x.dangerous_goods);return rows}
  function fieldsValid(){const pane=document.querySelector(`.wizard-pane[data-pane="${step}"]`);const invalid=[...pane.querySelectorAll('[required]')].find(x=>!x.checkValidity());if(invalid){invalid.reportValidity();return false}if(step===1&&!readItems().length){alert('Add cargo.');return false}if(step===2&&['collectionLat','collectionLng','deliveryLat','deliveryLng'].some(id=>!document.getElementById(id)?.value)){alert('Select both addresses from Google suggestions.');return false}return true}
  function show(){panes.forEach(x=>x.classList.toggle('active',+x.dataset.pane===step));steps.forEach(x=>x.classList.toggle('active',+x.dataset.step<=step));back.style.visibility=step===1?'hidden':'visible';next.style.display=step===max?'none':'inline-flex';if(step===max)review();window.scrollTo({top:0,behavior:'smooth'});queueSave()}
  next.onclick=()=>{if(fieldsValid()&&step<max){step++;show()}};back.onclick=()=>{if(step>1){step--;show()}};steps.forEach(x=>x.onclick=()=>{const target=+x.dataset.step;if(target<=step||fieldsValid()){step=target;show()}});
  function review(){const rows=calc();reviewCargo.textContent=`${rows.length} cargo line item${rows.length===1?'':'s'}`;reviewCargoLines.innerHTML=rows.map((i,n)=>`<p><b>${n+1}. ${esc(i.description||i.cargo_type)}</b><span>${i.quantity} × ${i.packaging_type||''} · ${money(i.actual_weight_kg)} kg · ${Number(i.volume_m3).toFixed(2)} m³</span></p>`).join('');reviewRoute.textContent=`${form.collection_city.value||'Pickup'} → ${form.delivery_city.value||'Drop-off'}`;reviewPickup.textContent=[form.collection_date.value,form.collection_time.value].filter(Boolean).join(' ')||'Not selected';const req=[...form.querySelectorAll('.requirements-grid input:checked')].map(x=>x.nextElementSibling.textContent);reviewRequirements.textContent=req.length?req.join(', '):'None selected';const km=+form.distance_km.value||0,min=+form.route_duration_minutes.value||0;reviewDistance.textContent=km?`${km.toFixed(1)} km · ${Math.floor(min/60)}h ${min%60}m`:'Pending route'}
  function payload(){const out={cargo_items:calc()};new FormData(form).forEach((v,k)=>{if(!['cargo_items_json','draft_id'].includes(k)){if(out[k]!==undefined)out[k]=[].concat(out[k],v);else out[k]=v}});return out}
  async function saveDraft(manual=false){try{const r=await fetch('/tms/api/customer/booking/drafts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:draftId,current_step:step,payload:payload()})});const d=await r.json();if(d.ok){draftId=d.id;document.getElementById('draftId').value=d.id;draftStatus.textContent=manual?'Draft saved':'Autosaved';localStorage.removeItem('freightflowBookingDraft')}}catch(e){localStorage.setItem('freightflowBookingDraft',JSON.stringify({step,payload:payload()}));draftStatus.textContent='Saved on this device'} }
  function queueSave(){clearTimeout(draftTimer);draftStatus.textContent='Saving…';draftTimer=setTimeout(()=>saveDraft(false),900)}document.getElementById('saveDraftButton').onclick=()=>saveDraft(true);form.addEventListener('input',queueSave);form.addEventListener('change',queueSave);
  function applyInitial(data){if(!data||!Object.keys(data).length)return;(data.cargo_items||[]).forEach(addItem);Object.entries(data).forEach(([k,v])=>{if(k==='cargo_items')return;const els=form.querySelectorAll(`[name="${CSS.escape(k)}"]`);els.forEach(el=>{if(el.type==='checkbox')el.checked=Array.isArray(v)?v.includes(el.value):Boolean(v)&&v!=='0';else if(el.type==='radio')el.checked=el.value===v;else el.value=Array.isArray(v)?v[0]:v??''})});step=Math.max(1,Math.min(+(data.current_step||1),4));calc()}
  if(initial.cargo_items?.length)applyInitial(initial);else addItem({cargo_type:'General Freight',packaging_type:'Pallets',quantity:1,length_cm:120,width_cm:100,height_cm:100,actual_weight_kg:1000});show();
  const addressConfig={
    collection:{
      input:'collectionAddress',city:'collectionCity',province:'collectionProvince',postal:'collectionPostal',
      lat:'collectionLat',lng:'collectionLng',place:'collectionPlaceId',help:'collectionAddressHelp'
    },
    delivery:{
      input:'deliveryAddress',city:'deliveryCity',province:'deliveryProvince',postal:'deliveryPostal',
      lat:'deliveryLat',lng:'deliveryLng',place:'deliveryPlaceId',help:'deliveryAddressHelp'
    }
  };

  const componentValue=(parts,type,shortName=false)=>{
    const part=(parts||[]).find(p=>(p.types||[]).includes(type));
    return part ? (shortName ? part.short_name : part.long_name) : '';
  };

  function normaliseCity(place){
    const parts=place.address_components||[];
    // In South Africa Google often returns the real town as postal_town while
    // locality may be a farm, township extension or cadastral area (e.g. "177 IQ").
    const candidates=[
      componentValue(parts,'postal_town'),
      componentValue(parts,'administrative_area_level_3'),
      componentValue(parts,'locality'),
      componentValue(parts,'sublocality_level_1'),
      componentValue(parts,'sublocality')
    ].filter(Boolean);
    const unsuitable=v=>/\b\d+\s*(IQ|IR|JR|IS|KU|LS|HS)\b/i.test(v)||/district municipality$/i.test(v);
    return candidates.find(v=>!unsuitable(v)) || candidates[0] || '';
  }

  function clearLocation(prefix){
    const c=addressConfig[prefix];
    [c.lat,c.lng,c.place].forEach(id=>{const el=document.getElementById(id);if(el)el.value=''});
    [c.city,c.province,c.postal].forEach(id=>{const el=document.getElementById(id);if(el)el.value=''});
    const input=document.getElementById(c.input);
    if(input){input.classList.remove('google-place-valid','google-place-invalid');delete input.dataset.verifiedValue;}
    const help=document.getElementById(c.help);
    if(help)help.textContent='Select a Google Maps suggestion to validate this address.';
    resetRoute('Select both verified addresses to calculate distance and ETA.');
  }

  function resetRoute(message){
    document.getElementById('distanceKm').value='';
    document.getElementById('routeDurationMinutes').value='';
    const summary=document.getElementById('routeSummary');
    summary.textContent=message;
    summary.classList.remove('route-ok');
    summary.classList.toggle('route-error',/could not|failed|choose|valid/i.test(message));
  }

  function calculateRoute(){
    const aLat=Number(document.getElementById('collectionLat').value),aLng=Number(document.getElementById('collectionLng').value);
    const bLat=Number(document.getElementById('deliveryLat').value),bLng=Number(document.getElementById('deliveryLng').value);
    if(!Number.isFinite(aLat)||!Number.isFinite(aLng)||!Number.isFinite(bLat)||!Number.isFinite(bLng)){
      resetRoute('Select both verified addresses to calculate distance and ETA.');return;
    }
    if(!window.google?.maps){resetRoute('Google Maps has not finished loading. Please try again.');return;}

    const summary=document.getElementById('routeSummary');
    summary.textContent='Calculating road distance and ETA…';
    summary.classList.remove('route-error','route-ok');

    // DirectionsService is used instead of DistanceMatrixService because many
    // browser keys have Directions enabled but not the legacy Distance Matrix API.
    const service=new google.maps.DirectionsService();
    service.route({
      origin:{lat:aLat,lng:aLng},destination:{lat:bLat,lng:bLng},
      travelMode:google.maps.TravelMode.DRIVING,
      provideRouteAlternatives:false,
      region:'ZA'
    },(result,status)=>{
      const leg=result?.routes?.[0]?.legs?.[0];
      if(status==='OK'&&leg?.distance?.value&&leg?.duration?.value){
        document.getElementById('distanceKm').value=(leg.distance.value/1000).toFixed(1);
        document.getElementById('routeDurationMinutes').value=Math.round(leg.duration.value/60);
        summary.textContent=`${leg.distance.text} · approximately ${leg.duration.text}`;
        summary.classList.remove('route-error');summary.classList.add('route-ok');
      }else{
        resetRoute(`Google Maps could not calculate this driving route (${status || 'UNKNOWN'}). Re-select both addresses from the suggestions.`);
      }
    });
  }

  window.initBookingPlaces=function(){
    if(!window.google?.maps?.places)return;
    Object.entries(addressConfig).forEach(([prefix,c])=>{
      const input=document.getElementById(c.input);
      if(!input)return;
      const autocomplete=new google.maps.places.Autocomplete(input,{
        componentRestrictions:{country:'za'},
        fields:['address_components','formatted_address','geometry','place_id','name'],
        types:['geocode']
      });
      input.addEventListener('keydown',e=>{if(e.key==='Enter')e.preventDefault()});
      input.addEventListener('input',()=>{
        if(input.dataset.verifiedValue!==undefined&&input.value!==input.dataset.verifiedValue)clearLocation(prefix);
      });
      autocomplete.addListener('place_changed',()=>{
        const place=autocomplete.getPlace();
        if(!place.geometry?.location){clearLocation(prefix);input.classList.add('google-place-invalid');return}
        const parts=place.address_components||[];
        const city=normaliseCity(place);
        const province=componentValue(parts,'administrative_area_level_1');
        const postal=componentValue(parts,'postal_code');
        const formatted=place.formatted_address||input.value;
        input.value=formatted;input.dataset.verifiedValue=formatted;
        input.classList.remove('google-place-invalid');input.classList.add('google-place-valid');
        document.getElementById(c.city).value=city;
        document.getElementById(c.province).value=province;
        document.getElementById(c.postal).value=postal;
        document.getElementById(c.lat).value=place.geometry.location.lat().toFixed(7);
        document.getElementById(c.lng).value=place.geometry.location.lng().toFixed(7);
        document.getElementById(c.place).value=place.place_id||'';
        document.getElementById(c.help).textContent=[
          'Google Maps address verified',city,province,postal
        ].filter(Boolean).join(' · ')+'.';
        calculateRoute();
      });
    });
  };

})();
