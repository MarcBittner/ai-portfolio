import { LightningElement, api } from 'lwc';

export default class AccessGrid extends LightningElement {
  @api org;
  answer;
  question;
  error;

  get defaults() {
    return `${this.org.sharing.internal} for staff, ${this.org.sharing.external} for portal users`;
  }
  get cases() {
    return this.org.cases.map((c) => ({ ...c, pii: c.Contains_PII__c === 'true' }));
  }
  get rows() {
    return this.org.users.map((user, i) => ({
      id: user.id,
      name: user.name,
      role: user.type === 'external' ? `${user.roleLabel}, external` : user.roleLabel,
      cells: this.org.cases.map((c, j) => {
        const can = this.org.matrix[i].cells[j];
        return {
          key: `${user.id}-${c.id}`,
          caseId: c.id,
          userId: user.id,
          text: can ? 'Sees' : 'No',
          cls: can ? 'yes' : 'no',
          label: `${user.name}, case ${c.id}: ${can ? 'can see' : 'cannot see'}. Explain`
        };
      })
    }));
  }

  async ask(event) {
    const { user, record } = event.currentTarget.dataset;
    const name = this.org.users.find((u) => u.id === user).name;
    this.error = undefined;
    try {
      const response = await fetch(`/api/access?user=${encodeURIComponent(user)}&case=${encodeURIComponent(record)}`);
      const body = await response.json();
      if (!response.ok) throw new Error(body.error);
      this.question = `${body.canRead ? 'Yes' : 'No'}: ${name} ${body.canRead ? 'can' : 'cannot'} see case ${record}`;
      this.answer = body.reasons.map((text, key) => ({ text, key }));
    } catch (error) {
      this.answer = undefined;
      this.error = `No answer (${error.message}).`;
    }
  }
}
