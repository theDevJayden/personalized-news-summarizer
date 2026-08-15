import spacy

# Load the English NLP pipeline
nlp = spacy.load("en_core_web_sm")

def extract_knowledge(text: str):
    """
    Parses article text to extract Entities and Subject-Verb-Object (SVO) triples.
    """
    if not text:
        return {"entities": [], "triples": []}

    doc = nlp(text)
    
    # 1. Extract Named Entities (People, Organizations, Locations, Products)
    entities = []
    for ent in doc.ents:
        if ent.label_ in ["PERSON", "ORG", "GPE", "LOC", "NORP", "PRODUCT"]:
            entities.append({
                "name": ent.text,
                "type": ent.label_
            })

    # 2. Extract Triples (Subject -> Predicate -> Object)
    triples = []
    for token in doc:
        if token.pos_ == "VERB":
            subject = None
            obj = None
            
            for child in token.children:
                if "subj" in child.dep_:
                    subject = child.text
                elif "obj" in child.dep_:
                    obj = child.text

            if subject and obj:
                triples.append({
                    "subject": subject,
                    "predicate": token.lemma_,
                    "object": obj
                })

    return {
        "entities": entities,
        "triples": triples
    }