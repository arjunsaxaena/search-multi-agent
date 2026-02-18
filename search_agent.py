import ollama
import sys_msgs
import requests
from bs4 import BeautifulSoup
import trafilatura
from colorama import init, Fore, Style

init(autoreset=True)
assistant_convo = [sys_msgs.assistant_msg]

def search_or_not():
    sys_msg = sys_msgs.search_or_not_msg

    response = ollama.chat(
        model="llama3.1:latest", 
        messages=[{'role': 'system', 'content': sys_msg}, assistant_convo[-1]]
    )

    content = response['message']['content']

    if 'true' in content.lower():
        return True
    else:
        return False

def generate_query():
    sys_msg = sys_msgs.query_msg
    query_msg = f'CREATE A QUERY FOR THIS PROMPT: \n{assistant_convo[-1]}'

    response = ollama.chat(
        model="llama3.1:latest", 
        messages=[{'role': 'system', 'content': sys_msg}, {'role': 'user', 'content': query_msg}]
    )

    content = response['message']['content']

    return content

def duck_duck_go_search(query):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }

    url = f'https://www.duckduckgo.com/html/?q={query}'

    response = requests.get(url, headers=headers)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, 'html.parser')

    results = []

    for i, result in enumerate(soup.find_all('div', class_='result'), start=1):
        if i > 10:
            break

        title_tag = result.find('a', class_='result__a')
        if not title_tag:
            continue

        link = title_tag['href']
        snippet_tag = result.find('div', class_='result__snippet')
        snippet = snippet_tag.text.strip() if snippet_tag else 'No Description Available'
        
        results.append({'id': i, 'link': link, 'search_description': snippet})

    return results

def best_search_msg(search_results, query):
    sys_msg = sys_msgs.best_search_msg
    best_msg = f'SEARCH RESULTS: {search_results} \nUSER PROMPT: {assistant_convo[-1]} \nSEARCH QUERY: {query}'

    for _ in range(2):
        try:
            response = ollama.chat(
                model="llama3.1:latest", 
                messages=[{'role': 'system', 'content': sys_msg}, {'role': 'user', 'content': best_msg}]
            )
            content = int(response['message']['content'])
            return content
        except:
            continue

    return 0

def scrape_webpage(url):
    try:
        downloaded = trafilatura.fetch_url(url=url)
        return trafilatura.extract(downloaded, include_formatting=True, include_links=True)
    except Exception as e:
        return None

def ai_search():
    content = None
    print(f'{Fore.LIGHTRED_EX}GENERATING SEARCH QUERY...{Style.RESET_ALL}')
    query = generate_query()
    print(f'{Fore.LIGHTGREEN_EX}SEARCHING DUCKDUCKGO FOR: {query}{Style.RESET_ALL}')

    if query[0] == '"':
        query = query[1:-1]

    search_results = duck_duck_go_search(query)
    context_found = False

    while not context_found and len(search_results) > 0:
        best_index = best_search_msg(search_results, query)
        try:
            page_link = search_results[best_index]['link']
        except:
            print(f'{Fore.LIGHTRED_EX}FAILED TO FIND BEST SEARCH RESULT, TRYING AGAIN...{Style.RESET_ALL}')
            continue

        page_content = scrape_webpage(page_link)
        search_results.pop(best_index)

        if page_content and contains_data_needed(page_content, query):
            content = page_content
            context_found = True

    return content

def contains_data_needed(search_content, query):
    sys_msg = sys_msgs.contains_data_msg
    needed_prompt = f'PAGE TEXT: {search_content} \nUSER PROMPT: {assistant_convo[-1]} \nSEARCH QUERY: {query}'

    response = ollama.chat(
        model="llama3.1:latest", 
        messages=[{'role': 'system', 'content': sys_msg}, {'role': 'user', 'content': needed_prompt}]
    )

    content = response['message']['content']

    if 'true' in content.lower():
        print(f'{Fore.LIGHTGREEN_EX}DATA FOUND IN SEARCH RESULT: {search_content}{Style.RESET_ALL}')
        return True
    else:
        print(f'{Fore.LIGHTRED_EX}DATA NOT RELEVANT TO USER PROMPT{Style.RESET_ALL}')
        return False

def stream_assistant_response():
    global assistant_convo # cannot modify w/o declaring global
    response_stream = ollama.chat(model="llama3.1:latest", messages=assistant_convo, stream=True) # stream=True means we get the response in chunks

    complete_response = ''
    print('ASSISTANT: ')

    for chunk in response_stream:
        print(f'{Fore.WHITE}{chunk["message"]["content"]}{Style.RESET_ALL}', end='', flush=True)
        complete_response += chunk['message']['content']

    assistant_convo.append({'role': 'assistant', 'content': complete_response})
    print('\n\n')

def main():
    global assistant_convo
    while(True):
        prompt = input(f'{Fore.LIGHTGREEN_EX}USER: {Style.RESET_ALL}')
        assistant_convo.append({'role': 'user', 'content': prompt})

        if search_or_not():
            content = ai_search()
            assistant_convo = assistant_convo[:-1]

            if content:
                prompt = f'SEARCH RESULT: {content} \n\nUSER PROMPT: {prompt}'
            else:
                prompt = (
                    f'USER PROMPT: \n{prompt} \n\nFAILED SEARCH: \nThe '
                    'AI search model was unable to extract any reliable data. Explain that '
                    'and ask if the user would like you to search again or respond '
                    'without web search context. Do not respond if a search was needed '
                    'and you are getting this message with anything but the above request '
                    'of how the user would like to proceed'
                )

            assistant_convo.append({'role': 'user', 'content': prompt})

        stream_assistant_response()

if __name__ == '__main__':
    main()