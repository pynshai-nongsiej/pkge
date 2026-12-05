"""Curated lexicons used by the deterministic extractor.

These are not answers or graph data: they are general-purpose named-entity
dictionaries that help classify mentions in *user documents*. Everything that
ends up in the graph still comes from the user's text, with evidence.
"""

from __future__ import annotations

TECHNOLOGIES: dict[str, str] = {
    # languages
    "python": "Python", "javascript": "JavaScript", "typescript": "TypeScript",
    "java": "Java", "c++": "C++", "c#": "C#", "go": "Go", "golang": "Go",
    "rust": "Rust", "ruby": "Ruby", "php": "PHP", "swift": "Swift", "kotlin": "Kotlin",
    "scala": "Scala", "julia": "Julia", "sql": "SQL", "html": "HTML", "css": "CSS",
    "r": "R", "bash": "Bash", "haskell": "Haskell", "elixir": "Elixir", "dart": "Dart",
    # frameworks / libraries
    "react": "React", "vue": "Vue", "angular": "Angular", "svelte": "Svelte",
    "next.js": "Next.js", "nextjs": "Next.js", "node.js": "Node.js", "nodejs": "Node.js",
    "django": "Django", "flask": "Flask", "fastapi": "FastAPI", "express": "Express",
    "spring": "Spring", "rails": "Rails", "laravel": "Laravel", "vite": "Vite",
    "tailwind": "Tailwind CSS", "tailwind css": "Tailwind CSS", "zustand": "Zustand",
    "react flow": "React Flow", "cytoscape": "Cytoscape.js", "d3": "D3.js",
    "numpy": "NumPy", "pandas": "Pandas", "scikit-learn": "scikit-learn",
    "pytorch": "PyTorch", "tensorflow": "TensorFlow", "keras": "Keras",
    "spacy": "spaCy", "nltk": "NLTK", "hugging face": "Hugging Face",
    "langchain": "LangChain", "llamaindex": "LlamaIndex", "ollama": "Ollama",
    "transformers": "Transformers", "sentence transformers": "Sentence Transformers",
    # data / infra
    "postgresql": "PostgreSQL", "postgres": "PostgreSQL", "mysql": "MySQL",
    "sqlite": "SQLite", "mongodb": "MongoDB", "redis": "Redis", "neo4j": "Neo4j",
    "elasticsearch": "Elasticsearch", "opensearch": "OpenSearch", "kafka": "Kafka",
    "rabbitmq": "RabbitMQ", "celery": "Celery", "docker": "Docker",
    "kubernetes": "Kubernetes", "terraform": "Terraform", "aws": "AWS",
    "azure": "Azure", "gcp": "Google Cloud", "git": "Git", "github": "GitHub",
    "linux": "Linux", "macos": "macOS", "windows": "Windows", "graphql": "GraphQL",
    "rest": "REST", "grpc": "gRPC", "openai": "OpenAI", "anthropic": "Anthropic",
    "claude": "Claude", "chatgpt": "ChatGPT", "gpt-4": "GPT-4", "llm": "LLM",
    "llms": "LLM", "rag": "RAG", "neo4j bloom": "Neo4j Bloom",
}

PROGRAMMING_LANGUAGES = {
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust", "Ruby",
    "PHP", "Swift", "Kotlin", "Scala", "Julia", "SQL", "HTML", "CSS", "R", "Bash",
    "Haskell", "Elixir", "Dart",
}

ORGANIZATIONS: dict[str, str] = {
    "google": "Google", "microsoft": "Microsoft", "apple": "Apple", "amazon": "Amazon",
    "meta": "Meta", "facebook": "Facebook", "ibm": "IBM", "intel": "Intel",
    "nvidia": "NVIDIA", "mozilla": "Mozilla", "cloudflare": "Cloudflare",
    "netflix": "Netflix", "spotify": "Spotify", "tesla": "Tesla", "spacex": "SpaceX",
    "nasa": "NASA", "cern": "CERN", "mit": "MIT", "stanford university": "Stanford University",
    "harvard university": "Harvard University", "openai": "OpenAI", "anthropic": "Anthropic",
    "deepmind": "DeepMind", "github": "GitHub", "postgresql global development group": "PostgreSQL Global Development Group",
}

PEOPLE: set[str] = {
    "Guido van Rossum", "Ada Lovelace", "Alan Turing", "Grace Hopper", "Linus Torvalds",
    "Dennis Ritchie", "Bjarne Stroustrup", "James Gosling", "Tim Berners-Lee",
    "Donald Knuth", "John McCarthy", "Geoffrey Hinton", "Yann LeCun", "Yoshua Bengio",
    "Andrej Karpathy", "Sam Altman", "Elon Musk", "Bill Gates", "Steve Jobs",
    "Mark Zuckerberg", "Satya Nadella", "Andrew Ng", "Fei-Fei Li", "Demis Hassabis",
    "Ilya Sutskever", "Noam Chomsky", "Marie Curie", "Albert Einstein", "Isaac Newton",
    "Charles Darwin", "Nikola Tesla", "Leonardo da Vinci", "William Shakespeare",
}

LOCATIONS: set[str] = {
    "United States", "USA", "United Kingdom", "UK", "London", "Paris", "Berlin",
    "Tokyo", "Beijing", "India", "China", "Germany", "France", "Japan", "Canada",
    "Australia", "New York", "San Francisco", "Silicon Valley", "Boston", "Seattle",
    "Amsterdam", "Zurich", "Singapore", "Europe", "Africa", "Asia", "California",
    "Texas", "Washington", "Mumbai", "Delhi", "Bangalore", "Sydney", "Toronto",
}

BOOKS: set[str] = {
    "The Art of Computer Programming", "Structure and Interpretation of Computer Programs",
    "Designing Data-Intensive Applications", "Clean Code", "The Pragmatic Programmer",
    "Introduction to Algorithms", "Deep Learning", "Attention Is All You Need",
    "The Mythical Man-Month", "Code Complete", "Refactoring",
}

CONCEPTS: dict[str, str] = {
    "artificial intelligence": "Artificial Intelligence",
    "machine learning": "Machine Learning",
    "deep learning": "Deep Learning",
    "neural network": "Neural Network",
    "neural networks": "Neural Networks",
    "natural language processing": "Natural Language Processing",
    "computer vision": "Computer Vision",
    "knowledge graph": "Knowledge Graph",
    "knowledge graphs": "Knowledge Graphs",
    "personal knowledge management": "Personal Knowledge Management",
    "knowledge management": "Knowledge Management",
    "semantic search": "Semantic Search",
    "vector search": "Vector Search",
    "vector similarity": "Vector Similarity",
    "semantic similarity": "Semantic Similarity",
    "embeddings": "Embeddings",
    "embedding": "Embeddings",
    "retrieval-augmented generation": "Retrieval-Augmented Generation",
    "retrieval augmented generation": "Retrieval-Augmented Generation",
    "large language model": "Large Language Model",
    "large language models": "Large Language Models",
    "graph database": "Graph Database",
    "graph databases": "Graph Databases",
    "graph visualization": "Graph Visualization",
    "data science": "Data Science",
    "information retrieval": "Information Retrieval",
    "reinforcement learning": "Reinforcement Learning",
    "supervised learning": "Supervised Learning",
    "unsupervised learning": "Unsupervised Learning",
    "transfer learning": "Transfer Learning",
    "named entity recognition": "Named Entity Recognition",
    "entity resolution": "Entity Resolution",
    "entity extraction": "Entity Extraction",
    "relationship extraction": "Relationship Extraction",
    "prompt engineering": "Prompt Engineering",
    "fine-tuning": "Fine-Tuning",
    "community detection": "Community Detection",
    "pagerank": "PageRank",
    "page rank": "PageRank",
    "centrality": "Centrality",
    "shortest path": "Shortest Path",
    "ontology": "Ontology",
    "taxonomy": "Taxonomy",
    "reasoning": "Reasoning",
    "open source": "Open Source",
    "distributed systems": "Distributed Systems",
    "microservices": "Microservices",
    "cloud computing": "Cloud Computing",
    "containerization": "Containerization",
    "data pipeline": "Data Pipeline",
    "data engineering": "Data Engineering",
    "analytics": "Analytics",
    "network analysis": "Network Analysis",
    "sentiment analysis": "Sentiment Analysis",
    "text mining": "Text Mining",
    "text processing": "Text Processing",
    "tokenization": "Tokenization",
    "lemmatization": "Lemmatization",
    "chunking": "Chunking",
    "caching": "Caching",
    "scalability": "Scalability",
    "authentication": "Authentication",
    "authorization": "Authorization",
    "privacy": "Privacy",
    "algorithms": "Algorithms",
    "data structures": "Data Structures",
    "software engineering": "Software Engineering",
    "web development": "Web Development",
    "api design": "API Design",
    "cybersecurity": "Cybersecurity",
    "distributed computing": "Distributed Computing",
    "database indexing": "Database Indexing",
    "query optimization": "Query Optimization",
    "incremental processing": "Incremental Processing",
    "graph traversal": "Graph Traversal",
    "graph analytics": "Graph Analytics",
}

ORG_SUFFIXES = (
    "inc", "inc.", "corp", "corp.", "corporation", "ltd", "ltd.", "llc", "gmbh",
    "university", "institute", "foundation", "laboratories", "labs", "company",
    "technologies", "systems", "group", "agency", "association", "council",
)

CONCEPT_SUFFIXES = (
    "intelligence", "learning", "network", "networks", "graph", "graphs", "database",
    "databases", "model", "models", "algorithm", "algorithms", "architecture",
    "engine", "system", "systems", "computing", "analysis", "visualization",
    "search", "knowledge", "reasoning", "retrieval", "processing", "engineering",
)

COMMON_CAPITALIZED = {
    "The", "This", "That", "These", "Those", "It", "He", "She", "They", "We", "I",
    "In", "On", "At", "By", "For", "With", "From", "To", "Of", "And", "Or", "But",
    "However", "Although", "When", "While", "After", "Before", "During", "If", "Then",
    "There", "Here", "What", "Which", "Who", "How", "Why", "Where", "A", "An", "As",
    "Chapter", "Section", "Figure", "Table", "Example", "Note", "Document", "Summary",
    "Introduction", "Conclusion", "References", "Abstract", "Monday", "Tuesday",
    "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "January", "February",
    "March", "April", "May", "June", "July", "August", "September", "October",
    "November", "December", "Today", "Yesterday", "Tomorrow", "Project",
}

PERSON_CUES = (
    "said", "says", "wrote", "created", "founded", "works", "worked", "joined",
    "born", "researcher", "engineer", "scientist", "professor", "author", "developer",
    "ceo", "founder", "led", "leads", "knows", "met",
)

DATE_RE = (
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|"
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{1,2}(?:,\s*\d{4})?|\b(?:19|20)\d{2}\b)"
)
