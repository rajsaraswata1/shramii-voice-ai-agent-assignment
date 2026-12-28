// mongosh voice_agent sql/mongo_queries.js
printjson(db.decisions.find({ needs_human: true }, { _id: 0 }).sort({ urgent: -1, visit_id: 1 }).toArray());
printjson(db.extractions.findOne({ visit_id: 9 }));
