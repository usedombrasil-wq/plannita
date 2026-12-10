// Cadernos digitais (fase 1), upsell de R$ 9,90. Nomes provisórios aprovados. No checkout a capa é o produto:
// sem "Exemplo ilustrativo" (Raul, 10/12); o selo continua nos planners.
// Spec: Shared/planner-personalizado/spec-checkout-caderno.md (Theo, 10/12). Os PDFs do Brenno não são editados.
const LISTA = [
  { id: '01', nome: 'Caderno Espiral Aesthetic', capa: '/cadernos/capa-01.png' },
  { id: '02', nome: 'Caderno Preto', capa: '/cadernos/capa-02.png' },
  { id: '03', nome: 'Caderno Lettering ENEM', capa: '/cadernos/capa-03.png' },
  { id: '04', nome: 'Caderno de Questões Erradas', capa: '/cadernos/capa-04.png' },
  { id: '05', nome: 'Caderno de Exatas', capa: '/cadernos/capa-05.png' },
];
// O nicho só muda a ordem: os sugeridos vêm primeiro; nada vem marcado.
const SUGERIDOS = {
  concurso: ['04'],
  faculdade: ['05', '03'],
  financas: ['02'],
  bemestar: ['01'],
  pet: ['01'],
};
const porId = (id) => LISTA.find((c) => c.id === id) || null;
module.exports = { LISTA, SUGERIDOS, porId };
