import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { ParisManuelsService, PariManuel } from '../services/paris-manuels';

const FUSEAU = 'Europe/Paris';
const ADRESSE_MAIL = 'pierre.ingrachen--boutantin@epfedu.fr';

// strTime est en UTC : on le convertit en heure française (date comprise, un match
// tardif peut changer de jour).
function enFrance(p: PariManuel): Date | null {
  if (!p.dateEvent) return null;
  const d = new Date(`${p.dateEvent}T${p.heure || '12:00:00'}Z`);
  return isNaN(d.getTime()) ? null : d;
}

function jourParis(p: PariManuel): string {
  const d = enFrance(p);
  if (!d) return p.dateEvent || '';
  return new Intl.DateTimeFormat('en-CA', { timeZone: FUSEAU }).format(d); // AAAA-MM-JJ
}

// Compétitions européennes uniquement : les championnats ne sont pas filtrables par compétition.
function estEurope(p: PariManuel): boolean {
  return /^UEFA\b/i.test(p.ligue ?? '');
}

@Component({
  selector: 'app-mes-paris',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './mes-paris.html',
  styleUrl: './mes-paris.css'
})
export class MesParis {
  paris: PariManuel[] = [];
  jourChoisi = '';
  competitionChoisie = '';

  constructor(private service: ParisManuelsService) {
    this.service.purger();
    this.paris = this.service.liste();
  }

  quand(p: PariManuel): string {
    const d = enFrance(p);
    if (!d) return p.dateEvent || 'Sans date';
    const texte = new Intl.DateTimeFormat('fr-FR', { timeZone: FUSEAU, day: '2-digit', month: '2-digit' }).format(d);
    if (!p.heure) return texte;
    const heure = new Intl.DateTimeFormat('fr-FR', { timeZone: FUSEAU, hour: '2-digit', minute: '2-digit' }).format(d);
    return `${texte} · ${heure}`;
  }

  jours(): { date: string; nb: number }[] {
    const nb = new Map<string, number>();
    for (const p of this.paris) {
      const d = jourParis(p);
      nb.set(d, (nb.get(d) ?? 0) + 1);
    }
    return [...nb.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([date, n]) => ({ date, nb: n }));
  }

  // Compétitions européennes présentes dans les notes (filtre proposé seulement s'il y en a).
  competitions(): { nom: string; nb: number }[] {
    const nb = new Map<string, number>();
    for (const p of this.paris) {
      if (estEurope(p)) nb.set(p.ligue!, (nb.get(p.ligue!) ?? 0) + 1);
    }
    return [...nb.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([nom, n]) => ({ nom, nb: n }));
  }

  // Notes affichées = jour choisi ET compétition choisie ; c'est aussi ce que reprend le mail.
  parisAffiches(): PariManuel[] {
    return this.paris.filter(p =>
      (!this.jourChoisi || jourParis(p) === this.jourChoisi)
      && (!this.competitionChoisie || p.ligue === this.competitionChoisie));
  }

  equipeChoisie(p: PariManuel): string {
    return p.equipe === 'home' ? p.domicile : p.equipe === 'away' ? p.exterieur : '';
  }

  // Ouvre la fenêtre de rédaction d'Outlook sur le web avec les notes affichées (jour filtré ou
  // toutes) : rien n'est envoyé à un serveur, c'est toi qui valides l'envoi dans Outlook.
  envoyerParMail(): void {
    const nombre = (v: number | null) => (v == null ? '?' : v.toFixed(2).replace('.', ','));
    const blocs = this.parisAffiches().map(p => {
      const lignes = [`${this.quand(p)}  ${p.domicile} - ${p.exterieur}`];
      const pari = [this.equipeChoisie(p), p.cote ? `@ ${nombre(p.cote)}` : ''].filter(Boolean).join(' ');
      if (pari) lignes.push(pari + (p.coteAttendue ? ` (attendue : ${nombre(p.coteAttendue)})` : ''));
      if (p.note) lignes.push(p.note.trim());
      return lignes.join('\n');
    });
    const sujet = (this.jourChoisi ? `Mes paris du ${this.jourChoisi.split('-').reverse().slice(0, 2).join('/')}` : 'Mes paris')
      + (this.competitionChoisie ? ` – ${this.competitionChoisie}` : '');
    const url = `https://outlook.office.com/mail/deeplink/compose?to=${encodeURIComponent(ADRESSE_MAIL)}`
      + `&subject=${encodeURIComponent(sujet)}&body=${encodeURIComponent(blocs.join('\n\n'))}`;
    window.open(url, '_blank', 'noopener');
  }

  supprimer(p: PariManuel): void {
    if (!confirm(`Supprimer les notes sur ${p.domicile} – ${p.exterieur} ?`)) return;
    this.service.supprimer(p.idMatch);
    this.paris = this.service.liste();
    if (this.jourChoisi && !this.paris.some(x => jourParis(x) === this.jourChoisi)) this.jourChoisi = '';
    if (this.competitionChoisie && !this.paris.some(x => x.ligue === this.competitionChoisie)) this.competitionChoisie = '';
  }
}
