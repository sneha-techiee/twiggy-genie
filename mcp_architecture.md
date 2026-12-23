* Host - The application the user interacts with. In our project, Twiggy's web application can be a host 
* mcp client - lives inside the host application and it sends request to mcp server (maintains a connection with the mcp server)
* mcp server- suppose external tool eg mysql- we wanna use .. we ll have to install mysql server, Exposes tools and their schemas to MCP clients. It receives tool calls and returns results

# lets understand 
suppose user asks... Where is my order?? from llm in our application, after llm decides and then host application that we'll make( it has mcp client) sends request to mcp server
Mcp client sends it to mcp server ... it retrieves data from relevant source and sends back and llm makes it ready for human to read (human-friendly)

important - llm can ask for which all tools do we have and can decide when query is asked, which tool to use it has tools to use and their schemas too 

# see flow-
1. User

"Where is my order?"

2. Host application + LLM

The LLM receives the user's message and available tool descriptions.

3. LLM selects a tool

track_order(order_id)

If the order ID is missing, it may ask the user for clarification.

4. MCP client

Sends the tool call and its arguments to the MCP server.

5. MCP server

Executes the track_order tool through our backend business logic.

6. Database

Provides the relevant order information.

7. Result returns to the LLM

The model turns the tool result into a human-friendly answer.

8. User

"Your order is out for delivery and should arrive in approximately 15 minutes."