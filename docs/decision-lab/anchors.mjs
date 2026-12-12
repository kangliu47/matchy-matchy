// Analysis only. In case 12 the fictional mailbox was reassigned.
export const anchorVersion = "anchors/1";
export const anchors = Object.fromEntries([
  ["01","different",true], ["02","same",true], ["03","same",false],
  ["04","same",true], ["05","different",false], ["06","different",true],
  ["07","same",true], ["08","same",true], ["09","different",true],
  ["10","different",false], ["11","same",true], ["12","different",true]
].map(([id,identity,sufficient]) => [id,{identity,sufficient}]));
