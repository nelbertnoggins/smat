import { DeliveryReceipts } from '../../third_party/agensh/delivery_receipts.ts';

const [action, directory, batchId] = process.argv.slice(2);
const receipts = new DeliveryReceipts(directory);
if (action === 'record') await receipts.record(batchId, [1], Date.now());
else if (action !== 'verify') throw Error('Invalid receipt action');
if (await receipts.read(batchId, [1]) === null) throw Error('Missing delivery receipt');
