# twiggy-genie
An AI-powered food ordering platform that enables users to discover restaurants, manage carts, and place orders through natural-language conversations and Model Context Protocol (MCP) tools.
Layer       	Technology	                 Responsibility
Backend	       Python + FastAPI	          APIs, business logic, authentication
MCP	Official   Python MCP SDK	          Expose the required commerce tools
Database	   PostgreSQL	              Users, restaurants, menus, carts, orders
AI	           Gemini API	              Natural-language understanding and tool calling
Frontend	   React + JavaScript + Vite  Chat interface and commerce UI
Validation	   Pydantic	                  Backend input and data validation
Testing	       pytest	                  Unit, integration and evaluation tests
Versioncontrol Git + GitHub	              Source control and public repository
Deployment	   Render + Vercel	              Host backend/MCP and frontend