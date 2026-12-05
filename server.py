import os
import uvicorn
if __name__=="__main__":
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    uvicorn.run("leadrescue.api:app",host=os.getenv("HOST","127.0.0.1"),
                port=int(os.getenv("PORT","8040")))
