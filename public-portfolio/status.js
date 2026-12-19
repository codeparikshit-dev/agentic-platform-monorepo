async function refresh() {
  let snapshot;
  try {
    const response = await fetch('status.json', {cache:'no-store'});
    if (response.ok) snapshot = await response.json();
  } catch {}
  const keys = ['billing','revenue','proxy','triage','qa','spatial'];
  const fresh = snapshot?.services && Math.abs(Date.now()-Date.parse(snapshot.checked_at)) < 180000;
  for (const label of document.querySelectorAll('[data-service]')) {
    label.textContent = fresh ? snapshot.services[label.dataset.service]+' · '+snapshot.checked_at : 'Current health unavailable';
  }
  const badge = document.getElementById('overall');
  if (badge) badge.textContent = fresh ? keys.filter(k=>snapshot.services[k]==='Healthy').length+' of 6 services healthy' : 'Current health unavailable';
}
refresh();
setInterval(refresh,60000);
