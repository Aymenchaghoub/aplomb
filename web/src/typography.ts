/** French puts a space before « ? » and inside quotes: it must not start a new line. */
export const typeset = (text: string) =>
  text.replace(/ +(?=[?!:;»])/g, "\u00a0").replace(/« +/g, "«\u00a0");

/** The same text with ordinary spaces, as it is searched and kept. */
export const plain = (text: string) => text.replace(/[\u00a0\u202f]/g, " ");
