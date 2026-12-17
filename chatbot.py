from openai import OpenAI
import pinecone
from typing import List, Dict
import os
from dotenv import load_dotenv

class Chatbot:
    def __init__(self):
        
        load_dotenv()
        
        
        self.client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY")
        )
        
        
        pinecone.init(
            api_key=os.getenv("PINECONE_API_KEY"),
            environment=os.getenv("PINECONE_ENVIRONMENT")
        )
        
        self.index_name = "chatbot-index"
        try:
            if self.index_name not in [index.name for index in pinecone.list_indexes()]:
                pinecone.create_index(
                    name=self.index_name,
                    dimension=1536,
                    metric="cosine"
                )
            self.index = pinecone.Index(self.index_name)
        except Exception as e:
            print(f"Warning: Could not initialize Pinecone index: {e}")
            self.index = None
        
        
        self.conversation_history = []

    def add_documents(self, documents: List[Dict]):
        """Add documents to the vector database"""
        if not self.index:
            print("Warning: Pinecone index not available, skipping document storage")
            return
            
        for doc in documents:
            if 'content' in doc and doc['content'].strip():
                try:
                    response = self.client.embeddings.create(
                        input=doc['content'],
                        model="text-embedding-ada-002"
                    )
                    embedding = response.data[0].embedding
                    
                    self.index.upsert(vectors=[{
                        'id': doc['url'],
                        'values': embedding,
                        'metadata': {
                            'url': doc['url'],
                            'title': doc.get('title', ''),
                            'content': doc['content']
                        }
                    }])
                except Exception as e:
                    print(f"Error adding document {doc['url']}: {e}")

    def get_relevant_context(self, query: str, top_k: int = 3) -> str:
        """Get relevant context for the query"""
        if not self.index:
            return "No context available - Pinecone index not initialized"
            
        try:
            response = self.client.embeddings.create(
                input=query,
                model="text-embedding-ada-002"
            )
            query_embedding = response.data[0].embedding
            
            results = self.index.query(
                vector=query_embedding,
                top_k=top_k,
                include_metadata=True
            )
            
            contexts = []
            for match in results['matches']:
                contexts.append(f"Title: {match['metadata']['title']}\nContent: {match['metadata']['content']}")
            
            return "\n\n".join(contexts)
        except Exception as e:
            return f"Error retrieving context: {str(e)}"

    def chat(self, user_input: str) -> str:
        """Chat with the user"""
        try:
            
            context = self.get_relevant_context(user_input)
            
            
            messages = [
                {"role": "system", "content": f"You are a helpful assistant. Use the following context to answer questions, but don't mention that you're using any context unless asked:\n\n{context}"},
                *self.conversation_history,
                {"role": "user", "content": user_input}
            ]
            
            
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=messages,
                temperature=0.7,
                max_tokens=500
            )
            
            
            self.conversation_history.append({"role": "user", "content": user_input})
            self.conversation_history.append({"role": "assistant", "content": response.choices[0].message.content})
            
            
            if len(self.conversation_history) > 10:
                self.conversation_history = self.conversation_history[-10:]
            
            return response.choices[0].message.content
            
        except Exception as e:
            return f"I apologize, but I encountered an error: {str(e)}"

    def clear_conversation(self):
        """Clear the conversation history"""
        self.conversation_history = []
