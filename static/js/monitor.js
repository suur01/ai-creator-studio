const monitor = document.querySelector('#monitor');
if (monitor && ['Pending', 'Processing'].includes(monitor.dataset.status)) {
    const byId = id => document.getElementById(id);
    async function poll() {
        try {
            const response = await fetch(monitor.dataset.url, {cache: 'no-store'});
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const job = await response.json();
            if (['Completed', 'Failed'].includes(job.status)) {
                location.reload();
                return;
            }
            byId('status').textContent = job.status;
            byId('status').className = `badge ${job.status}`;
            byId('progress').value = job.progress;
            byId('percent').textContent = `${job.progress}%`;
            byId('stage').textContent = job.stage;
            byId('logs').textContent = Object.entries(job.logs).map(([name, text]) => `--- ${name} ---\n${text}`).join('\n');
            byId('connection').textContent = '';
        } catch (error) {
            byId('connection').textContent = `Monitoring terputus: ${error.message}. Mencoba lagi.`;
        }
        setTimeout(poll, 2000);
    }
    poll();
}