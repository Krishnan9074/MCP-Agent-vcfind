import asyncio
import json
from typing import List, Dict, Any
from fastmcp import FastMCP
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

# Initialize FastMCP Server
mcp = FastMCP("FundingBrowser")

@mcp.tool()
async def scan_funding_page(url: str, keywords: List[str]) -> str:
    """
    Scans a specific URL for funding opportunities matching keywords.
    Returns a markdown summary of relevant sections.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        try:
            # random user agent to avoid basic blocking
            await page.set_extra_http_headers({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            })
            
            await page.goto(url, timeout=30000)
            content = await page.content()
            
            # Simple parsing logic (Production would use more robust parsing or visual analysis)
            soup = BeautifulSoup(content, 'html.parser')
            text = soup.get_text(separator=' ', strip=True)
            
            # Simple keyword filtering to reduce context window usage
            relevant_chunks = []
            lower_text = text.lower()
            
            found = False
            for word in keywords:
                if word.lower() in lower_text:
                    found = True
                    break
            
            if not found:
                return f"No funding keywords found on {url}"

            # Extract links that might be applications
            links = []
            for a in soup.find_all('a', href=True):
                href = a['href']
                link_text = a.get_text(strip=True)
                if any(k in link_text.lower() for k in ['apply', 'grant', 'funding', 'submit']):
                    links.append(f"[{link_text}]({href})")

            return f"**Analysis of {url}**\n\nFound relevant text. \n\n**Potential Application Links:**\n" + "\n".join(links[:10])

        except Exception as e:
            return f"Error scanning {url}: {str(e)}"
        finally:
            await browser.close()

@mcp.tool()
async def fill_application_form(url: str, form_data: Dict[str, Any]) -> str:
    """
    Navigates to a URL and attempts to fill inputs based on a dictionary of data.
    Keys in form_data should ideally match label text or input names.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False) # Headless=False to see it working
        page = await browser.new_page()
        
        try:
            await page.goto(url)
            
            result_log = []
            
            for key, value in form_data.items():
                # Heuristic: Try to find input by placeholder, label, or name
                try:
                    # Strategy 1: Label text
                    await page.get_by_label(key).fill(str(value))
                    result_log.append(f"Filled '{key}' by label.")
                    continue
                except:
                    pass

                try:
                    # Strategy 2: Placeholder
                    await page.get_by_placeholder(key).fill(str(value))
                    result_log.append(f"Filled '{key}' by placeholder.")
                    continue
                except:
                    result_log.append(f"FAILED to fill field '{key}' - element not found.")

            # In production, we would not auto-submit without verification.
            return f"Form Filling Attempt Log:\n" + "\n".join(result_log)

        except Exception as e:
            return f"Critical error filling form: {str(e)}"
        finally:
            # await browser.close() # Keep open for debugging in this demo
            pass

if __name__ == "__main__":
    mcp.run()