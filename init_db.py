import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from database import Base
from config import settings
import sys


async def init_database():
    async_engine = create_async_engine(
        settings.DATABASE_URL,
        echo=True,
        future=True
    )
    
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        print("数据库表创建成功！")
        
        await conn.execute(text("""
            CREATE EXTENSION IF NOT EXISTS postgis;
        """))
        print("PostGIS扩展启用成功！")
    
    await async_engine.dispose()


async def check_database():
    try:
        async_engine = create_async_engine(
            settings.DATABASE_URL,
            echo=False,
            future=True
        )
        
        async with async_engine.connect() as conn:
            result = await conn.execute(text("SELECT 1"))
            print("数据库连接成功！")
            
            try:
                await conn.execute(text("SELECT PostGIS_version();"))
                print("PostGIS 已安装并可用！")
            except Exception as e:
                print(f"警告: PostGIS 未安装或无法访问: {e}")
        
        await async_engine.dispose()
        return True
    except Exception as e:
        print(f"数据库连接失败: {e}")
        print("\n请确保:")
        print("1. PostgreSQL 数据库已启动")
        print("2. 数据库 'animal_rescue' 已创建")
        print("3. PostGIS 扩展已安装")
        print("4. 用户名和密码正确")
        return False


if __name__ == "__main__":
    print("=" * 50)
    print("流浪动物协同救助系统 - 数据库初始化")
    print("=" * 50)
    
    print(f"\n数据库连接: {settings.DATABASE_URL}")
    print("\n正在检查数据库连接...")
    
    if not asyncio.run(check_database()):
        sys.exit(1)
    
    print("\n正在初始化数据库表...")
    asyncio.run(init_database())
    
    print("\n" + "=" * 50)
    print("数据库初始化完成！")
    print("=" * 50)
    print("\n你现在可以运行以下命令启动服务:")
    print("  uvicorn main:app --reload --host 0.0.0.0 --port 8000")
    print("\n或直接运行:")
    print("  python main.py")
    print("\n然后访问:")
    print("  http://localhost:8000/static/index.html")
    print("  http://localhost:8000/docs (API文档)")
