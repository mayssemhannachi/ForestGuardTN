/*
 * dashboard.js - ForestGuard TN Dashboard
 * Mise a jour par polling toutes les secondes (interrogation du serveur).
 */

// Taille de la grille (sera mise a jour)
let GRID_SIZE = 50;

// Rafraichir l'etat toutes les secondes
setInterval(rafraichir, 1000);

function rafraichir() {
    fetch('/api/etat')
        .then(response => response.json())
        .then(data => {
            mettreAJourStations(data.stations);
            mettreAJourIncidents(data.incidents);
            mettreAJourCamions(data.camions);
            mettreAJourSimulation(data.simulation);
            dessinerCarte(data);
        })
        .catch(err => console.error('Erreur:', err));
}

function mettreAJourStations(stations) {
    let tbody = document.querySelector('#table-stations tbody');
    tbody.innerHTML = '';

    for (let s of stations) {
        let tr = document.createElement('tr');
        let classeStatut = 'statut-' + s.statut.toLowerCase().replace('_', '-');
        tr.innerHTML = `
            <td>${s.id}</td>
            <td>[${s.pos[0]}, ${s.pos[1]}]</td>
            <td class="${classeStatut}">${s.statut}</td>
        `;
        tbody.appendChild(tr);
    }
}

function mettreAJourIncidents(incidents) {
    let tbody = document.querySelector('#table-incidents tbody');
    tbody.innerHTML = '';

    if (incidents.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5">Aucun incident</td></tr>';
        return;
    }

    for (let inc of incidents) {
        let tr = document.createElement('tr');
        let classeStatut = 'statut-' + inc.statut.toLowerCase().replace('_', '-');
        tr.innerHTML = `
            <td>${inc.id}</td>
            <td>${inc.station}</td>
            <td>${inc.priorite}</td>
            <td class="${classeStatut}">${inc.statut}</td>
            <td>${inc.camions.join(', ') || '-'}</td>
        `;
        tbody.appendChild(tr);
    }
}

function mettreAJourCamions(camions) {
    let tbody = document.querySelector('#table-camions tbody');
    tbody.innerHTML = '';

    for (let c of camions) {
        let tr = document.createElement('tr');
        let classeEtat = 'etat-' + c.etat.toLowerCase().replace('_', '-');
        tr.innerHTML = `
            <td>${c.id}</td>
            <td>${c.brigade}</td>
            <td>[${c.pos[0]}, ${c.pos[1]}]</td>
            <td class="${classeEtat}">${c.etat}</td>
            <td>${c.incident || '-'}</td>
        `;
        tbody.appendChild(tr);
    }
}

function mettreAJourSimulation(sim) {
    let div = document.getElementById('info-simulation');
    if (!sim) {
        div.innerHTML = '<p>Aucune simulation pour le moment...</p>';
        return;
    }

    div.innerHTML = `
        <p><strong>Incident :</strong> ${sim.incident_id}
        | <strong>Durée :</strong> ${sim.duree.toFixed(2)}s
        | <strong>Taille grille :</strong> ${sim.taille}×${sim.taille}</p>
    `;

    // Dessiner la carte de probabilite
    if (sim.probas) {
        dessinerProbabilites(sim.probas, sim.taille);
    }
}

function dessinerCarte(data) {
    let canvas = document.getElementById('grille-canvas');
    let ctx = canvas.getContext('2d');
    let w = canvas.width;
    let h = canvas.height;

    // Fond
    ctx.fillStyle = '#0a0a1a';
    ctx.fillRect(0, 0, w, h);

    // Dessiner les stations
    for (let s of data.stations) {
        let x = (s.pos[0] / GRID_SIZE) * w;
        let y = (s.pos[1] / GRID_SIZE) * h;

        ctx.beginPath();
        ctx.arc(x, y, 6, 0, Math.PI * 2);
        ctx.fillStyle = s.statut === 'EN_LIGNE' ? '#00ff00' : '#ff0000';
        ctx.fill();
        ctx.strokeStyle = '#fff';
        ctx.lineWidth = 1;
        ctx.stroke();

        // Label
        ctx.fillStyle = '#aaa';
        ctx.font = '9px sans-serif';
        ctx.fillText(s.id, x + 8, y + 3);
    }

    // Dessiner les incidents
    for (let inc of data.incidents) {
        let x = (inc.pos[0] / GRID_SIZE) * w;
        let y = (inc.pos[1] / GRID_SIZE) * h;

        ctx.beginPath();
        ctx.arc(x, y, 10, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(255, 140, 0, 0.5)';
        ctx.fill();
        ctx.strokeStyle = '#ff8c00';
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.fillStyle = '#ff8c00';
        ctx.font = 'bold 10px sans-serif';
        ctx.fillText('🔥 ' + inc.id, x + 12, y + 3);
    }

    // Dessiner les camions
    for (let c of data.camions) {
        let x = (c.pos[0] / GRID_SIZE) * w;
        let y = (c.pos[1] / GRID_SIZE) * h;

        ctx.beginPath();
        ctx.rect(x - 4, y - 4, 8, 8);
        if (c.etat === 'DISPONIBLE') ctx.fillStyle = '#4488ff';
        else if (c.etat === 'EN_ROUTE') ctx.fillStyle = '#ff8c00';
        else ctx.fillStyle = '#ff0000';
        ctx.fill();
    }
}

function dessinerProbabilites(probas, taille) {
    let canvas = document.getElementById('simulation-canvas');
    let ctx = canvas.getContext('2d');
    let w = canvas.width;
    let h = canvas.height;

    let cellW = w / taille;
    let cellH = h / taille;

    for (let i = 0; i < taille; i++) {
        for (let j = 0; j < taille; j++) {
            let p = probas[i][j];
            if (p > 0) {
                // Degrade du jaune au rouge selon la probabilite
                let r = Math.min(255, Math.floor(255 * p));
                let g = Math.max(0, Math.floor(255 * (1 - p)));
                ctx.fillStyle = `rgba(${r}, ${g}, 0, ${Math.max(0.3, p)})`;
            } else {
                ctx.fillStyle = '#0a0a1a';
            }
            ctx.fillRect(j * cellW, i * cellH, cellW, cellH);
        }
    }
}

// Premier chargement
rafraichir();

