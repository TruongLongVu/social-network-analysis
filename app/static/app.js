const $ = id => document.getElementById(id);
const state = {personId: null, role: null, profile: null, feed: [], recommendationsVersion: 0, notificationTimer: null, editingPostId: null};
const drawerShell = document.querySelector('.shell');
function setDrawerOpen(open, returnFocus = false) {
  drawerShell.classList.toggle('drawer-open', open);
  document.body.classList.toggle('drawer-visible', open);
  $('drawer-close').setAttribute('aria-expanded', String(open));
  $('drawer-close').setAttribute('aria-label', open ? 'Thu gọn menu' : 'Mở rộng menu');
  if (returnFocus) $('drawer-close').focus();
}
$('drawer-close').onclick = () => setDrawerOpen(!drawerShell.classList.contains('drawer-open'), true);
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && drawerShell.classList.contains('drawer-open')) setDrawerOpen(false, true);
});
const palettes = ['#d9e6fb','#ffe3d6','#e8dcfb','#d6efe6','#ffe9b9','#f7d9e5'];
const avatarColor = id => palettes[Math.abs(Number(id) || 0) % palettes.length];
const initials = name => name.split(' ').slice(-2).map(word => word[0]).join('').toUpperCase();
const avatar = (name,id,extra='') => {const el=document.createElement('span');el.className=`avatar ${extra}`;el.style.background=avatarColor(id);el.textContent=initials(name);return el};
async function api(path, options={}) {let response;const headers={...(options.headers||{})};if(!(options.body instanceof FormData))headers['Content-Type']='application/json';try{response=await fetch(path,{...options,headers})}catch(error){throw new Error('Không kết nối được máy chủ web. Hãy kiểm tra Flask đang chạy rồi tải lại trang.')}const data=await response.json();if(!response.ok)throw new Error(data.message||'Có lỗi xảy ra.');return data}
function toast(text,bad=false){const el=$('toast');el.textContent=text;el.className=`toast visible ${bad?'bad':'success'}`;el.setAttribute('role',bad?'alert':'status');el.setAttribute('aria-live',bad?'assertive':'polite');clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.classList.remove('visible'),4200)}

function when(value){if(!value)return '';const date=new Date(value);return Number.isNaN(date.getTime())?value:date.toLocaleString('vi-VN',{dateStyle:'medium',timeStyle:'short'})}
const richTags=new Set(['p','br','h1','h2','h3','div','span','strong','b','em','i','u','s','a','ul','ol','li','blockquote','table','thead','tbody','tr','th','td','img']);
function appendRichContent(container,html){const doc=new DOMParser().parseFromString(String(html||''),'text/html');const copy=(source,parent)=>{source.childNodes.forEach(node=>{if(node.nodeType===Node.TEXT_NODE){parent.append(document.createTextNode(node.nodeValue));return}if(node.nodeType!==Node.ELEMENT_NODE)return;const tag=node.tagName.toLowerCase();if(['script','style','iframe','object','svg','math'].includes(tag))return;if(!richTags.has(tag)){copy(node,parent);return}const el=document.createElement(tag);if(tag==='a'){const href=node.getAttribute('href')||'';try{const parsed=new URL(href,location.origin);if(['http:','https:','mailto:'].includes(parsed.protocol)){el.href=parsed.href;el.target='_blank';el.rel='noopener noreferrer'}}catch{}}if(tag==='img'){const src=node.getAttribute('src')||'';if(!/^\/static\/uploads\/[a-f0-9]{32}\.(png|jpg|gif|webp)$/.test(src))return;el.src=src;el.alt=node.getAttribute('alt')||'';for(const dimension of ['width','height']){const value=node.getAttribute(dimension);if(value&&/^\d+$/.test(value))el.setAttribute(dimension,String(Math.min(Number(value),1600)))}}const style=node.getAttribute('style')||'';const align=style.match(/^\s*text-align\s*:\s*(left|center|right|justify)\s*;?\s*$/i);if(align)el.style.textAlign=align[1].toLowerCase();parent.append(el);copy(node,el)})};copy(doc.body,container)}
function plainRichText(html){const doc=new DOMParser().parseFromString(String(html||''),'text/html');return(doc.body.textContent||'').replace(/\s+/g,' ').trim()}
function makePersonRow(person,action,label,small){const row=document.createElement('div');row.className='person-row';row.append(avatar(person.name,person.id));const details=document.createElement('div');details.className='person-details';const strong=document.createElement('strong');strong.textContent=person.name;strong.className='clickable-name';strong.onclick=()=>showProfile(person.id);const sub=document.createElement('small');sub.textContent=small;details.append(strong,sub);row.append(details);if(label){const button=document.createElement('button');button.className='small-button';button.textContent=label;button.onclick=()=>action(person.id);row.append(button)}return row}
function switchView(view){document.querySelectorAll('.view').forEach(el=>el.classList.add('hidden'));$(`${view}-view`).classList.remove('hidden');document.querySelectorAll('.nav-link').forEach(el=>el.classList.toggle('active',el.dataset.view===view));$('view-title').textContent={feed:'Bảng tin',friends:'Bạn bè',search:'Tìm người dùng'}[view];document.querySelector('.content').scrollTo({top:0,behavior:'smooth'})}
async function loadProfile(){const data=await api(`/api/person/${state.personId}`);state.profile=data;const admin=state.role==='ADMIN';$('profile-name').textContent=admin?'Quản trị viên':data.profile.name;$('profile-subtitle').textContent=admin?`@${state.username}`:'Không gian kết nối của bạn';$('my-avatar').textContent=admin?'AD':initials(data.profile.name);$('my-avatar').style.background=admin?'#e8dcfb':avatarColor(state.personId);$('composer-avatar').textContent=initials(data.profile.name);$('composer-avatar').style.background=avatarColor(state.personId);$('friend-count').textContent=data.profile.friend_count.toLocaleString('vi-VN');renderPeople(data);const version=++state.recommendationsVersion;api(`/api/person/${state.personId}/recommendations`).then(recs=>{if(version===state.recommendationsVersion)renderRecommendations(recs.items)}).catch(error=>toast(error.message,true))}
function renderPeople(data){const f=$('friend-list');f.replaceChildren();data.friends.forEach(x=>f.append(makePersonRow(x,removeFriend,'Hủy kết bạn','Đã kết nối')));if(!data.friends.length)f.append(empty('Chưa có bạn bè.'));const incoming=$('inbound-list'),outgoing=$('outbound-list'),mini=$('inbound-mini');for(const el of [incoming,outgoing,mini])el.replaceChildren();data.inbound.forEach(x=>{incoming.append(makePersonRow(x,acceptRequest,'Chấp nhận',`Gửi ${when(x.created_at)}`));mini.append(makePersonRow(x,acceptRequest,'Đồng ý','Muốn kết nối với bạn'))});data.outbound.forEach(x=>outgoing.append(makePersonRow(x,cancelRequest,'Hủy',`Đã gửi · ${when(x.created_at)}`)));if(!data.inbound.length){incoming.append(empty('Chưa có lời mời đến.'));mini.append(empty('Chưa có lời mời mới.'))}if(!data.outbound.length)outgoing.append(empty('Chưa gửi lời mời nào.'))}
function renderRecommendations(recs){const target=$('recommendations');target.replaceChildren();recs.slice(0,6).forEach(x=>{const sent=x.sent,received=x.received;const label=sent?'Hủy':received?'Chấp nhận':'Kết bạn';const action=sent?cancelRequest:received?acceptRequest:sendRequest;const detail=sent?`Đã gửi · ${x.mutual_friends} bạn chung`:received?'Đã gửi lời mời cho bạn':`${x.mutual_friends} bạn chung`;target.append(makePersonRow(x,action,label,detail))});if(!recs.length)target.append(empty('Chưa có gợi ý kết bạn.'))}
function empty(text){const el=document.createElement('p');el.className='empty';el.textContent=text;return el}
async function loadFeed(){const data=await api(`/api/feed?viewer_id=${state.personId}`);state.feed=data.items;$('feed-count').textContent=`${data.items.length} bài viết`;$('feed-list').replaceChildren();data.items.forEach((post,index)=>$('feed-list').append(renderPost(post,index)));if(!data.items.length)$('feed-list').append(empty('Chưa có bài viết nào. Hãy đăng bài đầu tiên!'))}
function renderPostBase(post,index){const card=document.createElement('article');card.className=`post-card ${index%3===0?'blue':index%3===1?'cream':'lavender'}`;const head=document.createElement('div');head.className='post-head';head.append(avatar(post.author_name,post.author_id));const who=document.createElement('div');who.className='post-who';const name=document.createElement('strong');name.textContent=post.author_name;const time=document.createElement('small');time.textContent=when(post.created_at);who.append(name,time);head.append(who);card.append(head);const body=document.createElement('div');body.className='post-content';appendRichContent(body,post.content);card.append(body);const actions=document.createElement('div');actions.className='post-actions';const like=document.createElement('button');like.className=`text-button ${post.liked?'liked':''}`;like.textContent=`♥  ${post.liked?'Đã thích':'Thích'} · ${post.like_count}`;like.disabled=post.liked;like.onclick=()=>likePost(post.post_id);const comment=document.createElement('button');comment.className='text-button';comment.textContent=`▤  Bình luận · ${post.comment_count}`;comment.onclick=()=>toggleComments(post.post_id,comments);actions.append(like,comment);card.append(actions);const comments=document.createElement('div');comments.className='comments hidden';comments.dataset.postId=post.post_id;card.append(comments);return card}
async function toggleComments(postId,el){if(!el.classList.contains('hidden')){el.classList.add('hidden');return}el.classList.remove('hidden');await renderComments(postId,el)}
async function renderCommentsBase(postId,el){el.replaceChildren();const data=await api(`/api/posts/${encodeURIComponent(postId)}/comments`);data.items.forEach(x=>{const row=document.createElement('div');row.className='comment-row';row.append(avatar(x.name,x.author_id));const content=document.createElement('div');const name=document.createElement('strong');name.textContent=x.name;const body=document.createElement('p');body.textContent=x.content;content.append(name,body);row.append(content);el.append(row)});if(!data.items.length)el.append(empty('Chưa có bình luận.'));const form=document.createElement('form');form.className='comment-form';const input=document.createElement('input');input.placeholder='Viết bình luận...';input.maxLength=1000;input.required=true;const button=document.createElement('button');button.className='black-button';button.textContent='Gửi';form.append(input,button);form.onsubmit=async event=>{event.preventDefault();try{button.disabled=true;const result=await api(`/api/posts/${encodeURIComponent(postId)}/comments`,{method:'POST',body:JSON.stringify({author_id:state.personId,content:input.value})});toast(result.message);await loadFeed();const next=document.querySelector(`[data-post-id="${CSS.escape(postId)}"]`);next.classList.remove('hidden');await renderComments(postId,next)}catch(error){toast(error.message,true)}finally{button.disabled=false}};el.append(form)}
async function likePost(postId){try{const result=await api(`/api/posts/${encodeURIComponent(postId)}/like`,{method:'POST',body:JSON.stringify({person_id:state.personId})});toast(result.message);await loadFeed()}catch(error){toast(error.message,true)}}
async function sendRequest(id){try{const result=await api('/api/requests',{method:'POST',body:JSON.stringify({sender_id:state.personId,receiver_id:id})});toast(result.message);await loadProfile();if(!$('search-view').classList.contains('hidden') && $('search-input').value.trim()) await searchPeople()}catch(error){toast(error.message,true)}}
async function acceptRequest(id){try{const result=await api(`/api/requests/${id}/${state.personId}/accept`,{method:'POST'});toast(result.message);await loadProfile();if(!$('search-view').classList.contains('hidden') && $('search-input').value.trim()) await searchPeople()}catch(error){toast(error.message,true)}}
async function cancelRequest(id){try{const result=await api(`/api/requests/${state.personId}/${id}/cancel`,{method:'POST'});toast(result.message)}catch(error){toast(error.message,true)}finally{try{await loadProfile();if(!$('search-view').classList.contains('hidden') && $('search-input').value.trim()) await searchPeople()}catch(error){toast(error.message,true)}}}
async function removeFriend(id){if(!confirm('Hủy kết bạn với người này? Quan hệ bạn bè sẽ bị xóa khỏi Memgraph.'))return;try{const result=await api(`/api/friends/${id}/remove`,{method:'POST',body:JSON.stringify({person_id:state.personId})});toast(result.message);await loadProfile();if(!$('search-view').classList.contains('hidden') && $('search-input').value.trim()) await searchPeople()}catch(error){toast(error.message,true)}}

const postEditor=$('post-content');let editorRange=null;
function rememberEditorRange(){const selection=window.getSelection();if(selection&&selection.rangeCount&&postEditor.contains(selection.anchorNode))editorRange=selection.getRangeAt(0).cloneRange()}
function restoreEditorRange(){postEditor.focus();if(editorRange){const selection=window.getSelection();selection.removeAllRanges();selection.addRange(editorRange)}}
function insertEditorNode(node){restoreEditorRange();const selection=window.getSelection();if(editorRange&&postEditor.contains(editorRange.startContainer)){const range=editorRange.cloneRange();range.deleteContents();range.insertNode(node);range.setStartAfter(node);range.collapse(true);selection.removeAllRanges();selection.addRange(range)}else postEditor.append(node);rememberEditorRange()}
postEditor.addEventListener('keyup',rememberEditorRange);postEditor.addEventListener('mouseup',rememberEditorRange);postEditor.addEventListener('input',rememberEditorRange);
document.querySelectorAll('[data-editor-command]').forEach(button=>{button.onmousedown=event=>event.preventDefault();button.onclick=()=>{restoreEditorRange();const command=button.dataset.editorCommand;document.execCommand(command,false,button.dataset.editorValue||null);rememberEditorRange()}});
$('editor-block').onchange=event=>{restoreEditorRange();document.execCommand('formatBlock',false,event.target.value);rememberEditorRange()};
$('editor-link').onmousedown=event=>event.preventDefault();$('editor-link').onclick=()=>{const href=prompt('Nhập đường liên kết (https://...)');if(!href)return;try{const url=new URL(href);if(!['http:','https:','mailto:'].includes(url.protocol))throw new Error();restoreEditorRange();document.execCommand('createLink',false,url.href);rememberEditorRange()}catch{toast('Đường liên kết không hợp lệ.',true)}};
$('editor-table').onmousedown=event=>event.preventDefault();$('editor-table').onclick=()=>{restoreEditorRange();document.execCommand('insertHTML',false,'<table><tbody><tr><td>Nội dung</td><td>Nội dung</td></tr><tr><td>Nội dung</td><td>Nội dung</td></tr></tbody></table><p><br></p>');rememberEditorRange()};
$('editor-image').onmousedown=event=>event.preventDefault();$('editor-image').onclick=()=>{rememberEditorRange();$('post-image-input').value='';$('post-image-input').click()};
$('post-image-input').onchange=async event=>{const file=event.target.files[0];if(!file)return;try{const formData=new FormData();formData.append('image',file);const result=await api('/api/uploads/images',{method:'POST',body:formData});const image=document.createElement('img');image.setAttribute('src',result.url);image.alt='Ảnh bài viết';insertEditorNode(image)}catch(error){toast(error.message,true)}};
function clearPostEditor(){state.editingPostId=null;postEditor.replaceChildren();$('cancel-edit-post').classList.add('hidden');$('submit-post-button').innerHTML='Đăng bài <span>↗</span>'}
$('cancel-edit-post').onclick=clearPostEditor;
$('composer').onsubmit=async event=>{event.preventDefault();const button=$('submit-post-button'),editingId=state.editingPostId;const path=editingId?`/api/posts/${encodeURIComponent(editingId)}`:'/api/posts';try{button.disabled=true;const result=await api(path,{method:editingId?'PUT':'POST',body:JSON.stringify({author_id:state.personId,content:postEditor.innerHTML})});clearPostEditor();toast(result.message);await loadFeed();if(editingId&&!$('profile-view').classList.contains('hidden'))await loadPublicProfile(state.profilePersonId)}catch(error){toast(error.message,true)}finally{button.disabled=false}};
document.querySelectorAll('.nav-link').forEach(button=>button.onclick=()=>{if(button.dataset.view==='profile')state.profilePersonId=state.personId;switchView(button.dataset.view)});




async function searchPeopleBase() {
  const term = $('search-input').value.trim();
  if (term.length < 2) return;
  const target = $('search-results');
  target.replaceChildren(empty('Đang tìm kiếm…'));
  try {
    const data = await api(`/api/people/search?q=${encodeURIComponent(term)}&viewer_id=${state.personId}`);
    target.replaceChildren();
    data.items.forEach(person => {
      const label = person.friends ? 'Hủy kết bạn' : person.sent ? 'Hủy' : person.received ? 'Chấp nhận' : 'Kết bạn';
      const action = person.friends ? removeFriend : person.sent ? cancelRequest : person.received ? acceptRequest : sendRequest;
      const status = person.friends ? 'Đã là bạn bè' : person.sent ? 'Đã gửi lời mời' : person.received ? 'Đã gửi lời mời cho bạn' : 'Có thể kết nối';
      target.append(makePersonRow(person, action, label, status));
    });
    if (!data.items.length) target.append(empty('Không tìm thấy người dùng phù hợp.'));
  } catch (error) {
    target.replaceChildren(empty(error.message));
  }
}
$('open-search').onclick = () => { switchView('search'); $('search-input').focus(); };
$('search-form').onsubmit = event => { event.preventDefault(); searchPeople(); };







function switchView(view) {
  if (window.matchMedia('(max-width: 800px)').matches) setDrawerOpen(false);
  document.querySelectorAll('.view').forEach(el => el.classList.add('hidden'));
  $(`${view}-view`).classList.remove('hidden');
  document.querySelectorAll('.nav-link').forEach(el => el.classList.toggle('active', el.dataset.view === view));
  $('view-title').textContent = {feed:'Bảng tin',friends:'Bạn bè',search:'Tìm kiếm',profile:'Trang cá nhân','admin-users':'Người dùng','admin-posts':'Bài viết','admin-graph':'Đồ thị DB'}[view];
  document.querySelector('.content').scrollTo({top:0,behavior:'smooth'});
  if (view === 'profile') loadPublicProfile(state.profilePersonId ?? state.personId);
  
  if (view === 'admin-users') loadAdminPeople();
  if (view === 'admin-posts') loadAdminPosts();
  if (view === 'admin-graph') loadAdminGraph();
}
function canManage(authorId) { return state.role === 'ADMIN' || Number(authorId) === state.personId; }
function actionButton(label, handler) {
  const button = document.createElement('button'); button.className='text-button'; button.textContent=label; button.onclick=handler; return button;
}
function renderPost(post,index) {
  const card=renderPostBase(post,index);
  if (canManage(post.author_id)) {
    const actions=card.querySelector('.post-actions');
    actions.append(actionButton('Sửa',()=>editPost(post)),actionButton('Xóa',()=>deletePost(post)));
  }
  card.querySelector('.post-who strong').onclick=()=>showProfile(post.author_id);
  card.querySelector('.post-who strong').classList.add('clickable-name');
  return card;
}
async function editPost(post) {
  state.editingPostId=post.post_id;postEditor.replaceChildren();appendRichContent(postEditor,post.content);$('cancel-edit-post').classList.remove('hidden');$('submit-post-button').textContent='Lưu chỉnh sửa';$('composer').scrollIntoView({behavior:'smooth',block:'center'});postEditor.focus()
}
async function deletePost(post) {
  if(!confirm('Xóa bài viết này và toàn bộ bình luận liên quan?')) return;
  try {const result=await api(`/api/posts/${encodeURIComponent(post.post_id)}`,{method:'DELETE'});toast(result.message);await loadFeed();if(!$('profile-view').classList.contains('hidden')) await loadPublicProfile(post.author_id)} catch(error){toast(error.message,true)}
}
async function renderComments(postId,el) {
  await renderCommentsBase(postId,el);
  const data=await api(`/api/posts/${encodeURIComponent(postId)}/comments`);
  const rows=el.querySelectorAll('.comment-row');
  data.items.forEach((comment,index)=>{
    if(!canManage(comment.author_id) || !rows[index]) return;
    rows[index].append(actionButton('Sửa',()=>editComment(postId,comment)),actionButton('Xóa',()=>deleteComment(postId,comment)));
  });
}
async function editComment(postId,comment) {
  const content=prompt('Sửa bình luận:',comment.content);
  if(content===null || content.trim()===comment.content) return;
  try{const result=await api(`/api/comments/${encodeURIComponent(comment.comment_id)}`,{method:'PUT',body:JSON.stringify({content})});toast(result.message);await loadFeed();reopenComments(postId)}catch(error){toast(error.message,true)}
}
async function deleteComment(postId,comment) {
  if(!confirm('Xóa bình luận này?')) return;
  try{const result=await api(`/api/comments/${encodeURIComponent(comment.comment_id)}`,{method:'DELETE'});toast(result.message);await loadFeed();reopenComments(postId)}catch(error){toast(error.message,true)}
}
async function reopenComments(postId){const el=document.querySelector(`[data-post-id="${CSS.escape(postId)}"]`);if(el){el.classList.remove('hidden');await renderComments(postId,el)}}
async function searchPeople() {
  await searchPeopleBase();
  const term=$('search-input').value.trim(); if(term.length<2)return;
  const target=$('post-search-results');target.replaceChildren(empty('Đang tìm bài viết…'));
  try{const data=await api(`/api/posts/search?q=${encodeURIComponent(term)}`);target.replaceChildren();data.items.forEach(post=>{
    const card=document.createElement('article');card.className='post-card blue';
    const name=document.createElement('strong');name.textContent=post.author_name;name.className='clickable-name';name.onclick=()=>showProfile(post.author_id);
    const content=document.createElement('div');content.className='post-content';appendRichContent(content,post.content);
    const time=document.createElement('small');time.textContent=when(post.created_at);
    card.append(name,content,time);target.append(card);
  });if(!data.items.length)target.append(empty('Không tìm thấy bài viết phù hợp.'))}catch(error){target.replaceChildren(empty(error.message))}
}
async function loadPublicProfile(personId) {
  try{const data=await api(`/api/profile/${personId}`);$('public-profile-name').textContent=data.profile.name;$('public-profile-count').textContent=`${data.profile.friend_count} bạn bè · ${data.posts.length} bài viết`;
    const target=$('profile-posts');target.replaceChildren();data.posts.forEach((post,index)=>target.append(renderPost({...post,author_id:personId,author_name:data.profile.name},index)));
    if(!data.posts.length)target.append(empty('Chưa có bài viết.'));
  }catch(error){toast(error.message,true)}
}
function showProfile(personId){state.profilePersonId=personId;switchView('profile')}
function notificationSymbol(type){return type==='FRIEND_REQUEST'||type==='FRIEND_ACCEPTED'?'♧':type==='POST_LIKE'?'♥':'▤'}
function renderNotifications(items){const target=$('notification-list');target.replaceChildren();if(!items.length){target.append(empty('Chưa có thông báo mới.'));return}items.forEach(item=>{const button=document.createElement('button');button.type='button';button.className=`notification-item ${item.read?'':'unread'}`;button.dataset.type=item.type;const symbol=document.createElement('span');symbol.className='notification-symbol';symbol.textContent=notificationSymbol(item.type);const copy=document.createElement('span');copy.className='notification-copy';const message=document.createElement('strong');message.textContent=item.message;const time=document.createElement('small');time.textContent=when(item.created_at);copy.append(message,time);button.append(symbol,copy);button.onclick=()=>openNotification(item);target.append(button)})}
async function loadNotifications(silent=true){if(state.role!=='USER')return;try{const data=await api('/api/notifications');const badge=$('notification-count');badge.textContent=data.unread_count>99?'99+':String(data.unread_count);badge.classList.toggle('hidden',data.unread_count===0);$('notification-button').setAttribute('aria-label',data.unread_count?`Thông báo, ${data.unread_count} chưa đọc`:'Thông báo');renderNotifications(data.items)}catch(error){$('notification-list').replaceChildren(empty('Không tải được thông báo. Đóng rồi mở chuông để thử lại.'));if(!silent)toast(error.message,true)}}
async function openNotification(item){try{await api(`/api/notifications/${encodeURIComponent(item.id)}/read`,{method:'POST'});$('notification-panel').classList.add('hidden');$('notification-button').setAttribute('aria-expanded','false');await loadNotifications();if(item.type==='FRIEND_REQUEST'||item.type==='FRIEND_ACCEPTED'){await loadProfile();switchView('friends')}else{switchView('feed');await loadFeed()}}catch(error){toast(error.message,true)}}
$('notification-button').onclick=async()=>{const panel=$('notification-panel'),open=panel.classList.contains('hidden');panel.classList.toggle('hidden',!open);$('notification-button').setAttribute('aria-expanded',String(open));if(open)await loadNotifications(false)};
$('notification-read-all').onclick=async()=>{try{await api('/api/notifications/read-all',{method:'POST'});await loadNotifications()}catch(error){toast(error.message,true)}};
document.addEventListener('click',event=>{if(!$('notification-area').contains(event.target)){$('notification-panel').classList.add('hidden');$('notification-button').setAttribute('aria-expanded','false')}});
const adminPages={people:1,posts:1};
async function loadAdminPeople(){
  try{const params=new URLSearchParams({page:String(adminPages.people),q:$('admin-people-search').value.trim(),status:$('admin-people-status').value});const data=await api(`/api/admin/people?${params}`);const target=$('admin-people-list');target.replaceChildren();
    $('admin-people-total').textContent=`${data.total.toLocaleString('vi-VN')} hồ sơ`;
    $('admin-people-page').textContent=`Trang ${data.page} / ${Math.max(1,Math.ceil(data.total/data.page_size))}`;
    $('admin-people-prev').disabled=data.page<=1;$('admin-people-next').disabled=data.page*data.page_size>=data.total;
    data.items.forEach(person=>{const row=document.createElement('div');row.className='admin-row';const info=document.createElement('div');const name=document.createElement('strong');name.textContent=person.name;const status=document.createElement('small');status.textContent=person.username?`@${person.username} · ${person.active?'Đang hoạt động':'Đã khóa'}`:'Đang chờ đồng bộ tài khoản';info.append(name,status);row.append(info);
      if(person.account_id)row.append(actionButton(person.active?'Khóa':'Mở khóa',()=>updateAccount(person.account_id,{active:!person.active})));target.append(row)});
    if(!data.items.length)target.append(empty('Không tìm thấy người dùng phù hợp.'));
  }catch(error){toast(error.message,true)}
}
async function loadAdminPosts(){
  try{const params=new URLSearchParams({page:String(adminPages.posts),q:$('admin-posts-search').value.trim(),source:$('admin-posts-source').value});const data=await api(`/api/admin/posts?${params}`);const target=$('admin-post-list');target.replaceChildren();
    $('admin-posts-total').textContent=`${data.total.toLocaleString('vi-VN')} bài viết`;
    $('admin-posts-page').textContent=`Trang ${data.page} / ${Math.max(1,Math.ceil(data.total/data.page_size))}`;
    $('admin-posts-prev').disabled=data.page<=1;$('admin-posts-next').disabled=data.page*data.page_size>=data.total;
    data.items.forEach(post=>{const card=document.createElement('article');card.className='admin-post';const meta=document.createElement('div');meta.className='admin-post-meta';meta.textContent=`${post.author_name} · ${when(post.created_at)}`;const body=document.createElement('div');body.className='post-content';appendRichContent(body,post.content);const button=actionButton('Xóa bài viết',()=>deleteAdminPost(post));card.append(meta,body,button);target.append(card)});
    if(!data.items.length)target.append(empty('Chưa có bài viết.'))
  }catch(error){toast(error.message,true)}
}
async function deleteAdminPost(post){if(!confirm('Xóa bài viết này và toàn bộ bình luận liên quan?'))return;try{const result=await api(`/api/posts/${encodeURIComponent(post.post_id)}`,{method:'DELETE'});toast(result.message);loadAdminPosts()}catch(error){toast(error.message,true)}}
async function updateAccount(accountId,change){try{const result=await api(`/api/admin/accounts/${encodeURIComponent(accountId)}`,{method:'PATCH',body:JSON.stringify(change)});toast(result.message);loadAdminPeople()}catch(error){toast(error.message,true)}}

function renderGraphStats(summary){
  const cards=[['Hồ sơ',summary.people],['Bạn bè',summary.friendships],['Tài khoản',summary.accounts],['Bài viết',summary.posts],['Bình luận',summary.comments],['Lượt thích',summary.likes],['Thông báo',summary.notifications],['Lời mời chờ',summary.pendingRequests]];
  const target=$('admin-graph-stats');target.replaceChildren();cards.forEach(([label,value])=>{const card=document.createElement('div');card.className='graph-stat';const caption=document.createElement('small');caption.textContent=label;const number=document.createElement('strong');number.textContent=Number(value||0).toLocaleString('vi-VN');card.append(caption,number);target.append(card)})
}
function svgElement(tag,attrs={}){const el=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [key,value] of Object.entries(attrs))el.setAttribute(key,String(value));return el}
const graphView={x:0,y:0,scale:1,layer:null,pointerId:null,lastPoint:null,dragged:false};
function graphPoint(svg,clientX,clientY){const point=svg.createSVGPoint();point.x=clientX;point.y=clientY;return point.matrixTransform(svg.getScreenCTM().inverse())}
function applyGraphTransform(){if(graphView.layer)graphView.layer.setAttribute('transform',`translate(${graphView.x} ${graphView.y}) scale(${graphView.scale})`);$('graph-zoom-level').textContent=`${Math.round(graphView.scale*100)}%`}
function zoomGraph(nextScale,anchor){const center=anchor||{x:420,y:260};const scale=Math.max(.55,Math.min(2.6,nextScale));const localX=(center.x-graphView.x)/graphView.scale;const localY=(center.y-graphView.y)/graphView.scale;graphView.scale=scale;graphView.x=center.x-localX*scale;graphView.y=center.y-localY*scale;applyGraphTransform()}
function resetGraphView(){graphView.x=0;graphView.y=0;graphView.scale=1;applyGraphTransform()}
const graphSvg=$('admin-graph-canvas');
graphSvg.addEventListener('wheel',event=>{if(!graphView.layer)return;event.preventDefault();zoomGraph(graphView.scale*(event.deltaY<0?1.12:1/1.12),graphPoint(graphSvg,event.clientX,event.clientY))},{passive:false});
graphSvg.addEventListener('pointerdown',event=>{if(event.button!==0||!graphView.layer)return;graphView.pointerId=event.pointerId;graphView.lastPoint=graphPoint(graphSvg,event.clientX,event.clientY);graphView.dragged=false;graphSvg.setPointerCapture(event.pointerId)});
graphSvg.addEventListener('pointermove',event=>{if(event.pointerId!==graphView.pointerId||!graphView.lastPoint)return;const point=graphPoint(graphSvg,event.clientX,event.clientY);const dx=point.x-graphView.lastPoint.x,dy=point.y-graphView.lastPoint.y;if(Math.abs(dx)+Math.abs(dy)>1){graphView.dragged=true;graphSvg.classList.add('is-dragging')}graphView.x+=dx;graphView.y+=dy;graphView.lastPoint=point;applyGraphTransform()});
function finishGraphPan(event){if(event.pointerId!==graphView.pointerId)return;if(graphSvg.hasPointerCapture(event.pointerId))graphSvg.releasePointerCapture(event.pointerId);graphView.pointerId=null;graphView.lastPoint=null;graphSvg.classList.remove('is-dragging');if(graphView.dragged)setTimeout(()=>{graphView.dragged=false},100)}
graphSvg.addEventListener('pointerup',finishGraphPan);graphSvg.addEventListener('pointercancel',finishGraphPan);
document.addEventListener('keydown',event=>{if($('admin-graph-view').classList.contains('hidden'))return;if(event.key==='+'||event.key==='=')zoomGraph(graphView.scale*1.12);if(event.key==='-')zoomGraph(graphView.scale/1.12);if(event.key==='0')resetGraphView()});
$('graph-zoom-in').onclick=()=>zoomGraph(graphView.scale*1.2);$('graph-zoom-out').onclick=()=>zoomGraph(graphView.scale/1.2);$('graph-zoom-reset').onclick=resetGraphView;
function renderAdminGraph(data){
  const svg=$('admin-graph-canvas');svg.replaceChildren();graphView.x=0;graphView.y=0;graphView.scale=1;graphView.layer=svgElement('g',{class:'graph-layer'});svg.append(graphView.layer);const layer=graphView.layer;const center={x:420,y:260};const positions=new Map([[data.focus.id,center]]);const neighbors=data.nodes.filter(node=>!node.focus);const radius=neighbors.length>8?205:178;
  neighbors.forEach((node,index)=>{const angle=(-Math.PI/2)+(2*Math.PI*index/Math.max(neighbors.length,1));positions.set(node.id,{x:center.x+Math.cos(angle)*radius,y:center.y+Math.sin(angle)*radius})});
  data.edges.forEach(edge=>{const from=positions.get(edge.source),to=positions.get(edge.target);if(!from||!to)return;layer.append(svgElement('line',{x1:from.x,y1:from.y,x2:to.x,y2:to.y,class:'graph-edge'}))});
  [...data.nodes].sort((a,b)=>Number(a.focus)-Number(b.focus)).forEach(node=>{const point=positions.get(node.id);const group=svgElement('g',{class:`graph-node ${node.focus?'is-focus':''}`,role:'button',tabindex:'0','aria-label':`${node.name}, ${node.degree} bạn bè`});group.onclick=()=>{if(!graphView.dragged)loadAdminGraph(node.id)};group.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();loadAdminGraph(node.id)}};group.append(svgElement('circle',{cx:point.x,cy:point.y,r:node.focus?37:29}));const initialsText=node.name.split(/\s+/).slice(-2).map(part=>part[0]||'').join('').toUpperCase();const initialsNode=svgElement('text',{x:point.x,y:point.y+5,class:'graph-initials','text-anchor':'middle'});initialsNode.textContent=initialsText;group.append(initialsNode);const label=svgElement('text',{x:point.x,y:point.y+(node.focus?57:48),class:'graph-label','text-anchor':'middle'});label.textContent=node.name.length>22?`${node.name.slice(0,20)}…`:node.name;group.append(label);const degree=svgElement('text',{x:point.x,y:point.y+(node.focus?73:63),class:'graph-degree','text-anchor':'middle'});degree.textContent=`${Number(node.degree).toLocaleString('vi-VN')} bạn`;group.append(degree);layer.append(group)});applyGraphTransform();
  const details=$('admin-graph-details');details.replaceChildren();const title=document.createElement('h3');title.textContent=data.focus.name;const rows=[['Tài khoản',data.focus.username?`@${data.focus.username} · ${data.focus.account_active?'Đang hoạt động':'Đã khóa'}`:'Chưa có tài khoản'],['Bạn bè',Number(data.focus.friend_count).toLocaleString('vi-VN')],['Bài viết',Number(data.focus.post_count).toLocaleString('vi-VN')],['Bình luận đã viết',Number(data.focus.comment_count).toLocaleString('vi-VN')],['Đang hiển thị',`${data.visibleFriendCount} kết nối trực tiếp`]];details.append(title);rows.forEach(([label,value])=>{const item=document.createElement('div');item.className='graph-detail-row';const caption=document.createElement('span');caption.textContent=label;const result=document.createElement('strong');result.textContent=value;item.append(caption,result);details.append(item)});const listTitle=document.createElement('h4');listTitle.textContent='Các nút trong sơ đồ';details.append(listTitle);data.nodes.forEach(node=>{const button=document.createElement('button');button.type='button';button.className=`graph-node-row ${node.focus?'selected':''}`;button.textContent=`${node.name} · ${Number(node.degree).toLocaleString('vi-VN')} bạn`;button.onclick=()=>loadAdminGraph(node.id);details.append(button)})
}
async function loadAdminGraph(personId){
  const svg=$('admin-graph-canvas');if(!svg)return;svg.replaceChildren();const loading=svgElement('text',{x:420,y:260,'text-anchor':'middle'});loading.textContent='Đang tải đồ thị từ Memgraph…';svg.append(loading);
  try{const query=personId==null?'':'?person_id='+encodeURIComponent(personId);const data=await api(`/api/admin/graph${query}`);renderGraphStats(data.summary);renderAdminGraph(data)}catch(error){svg.replaceChildren();const message=svgElement('text',{x:420,y:260,'text-anchor':'middle'});message.textContent=error.message;$('admin-graph-details').replaceChildren(empty(error.message));toast(error.message,true)}
}
let graphSearchTimer;
$('admin-graph-search').oninput=()=>{clearTimeout(graphSearchTimer);const term=$('admin-graph-search').value.trim();const panel=$('admin-graph-search-results');if(term.length<2){panel.classList.add('hidden');panel.replaceChildren();return}graphSearchTimer=setTimeout(async()=>{try{const data=await api(`/api/people/search?q=${encodeURIComponent(term)}`);panel.replaceChildren();data.items.forEach(person=>{const button=document.createElement('button');button.type='button';button.textContent=person.name;button.onclick=()=>{$('admin-graph-search').value=person.name;panel.classList.add('hidden');loadAdminGraph(person.id)};panel.append(button)});if(!data.items.length)panel.append(empty('Không tìm thấy người dùng.'));panel.classList.remove('hidden')}catch(error){toast(error.message,true)}},250)};
document.addEventListener('click',event=>{if(!$('admin-graph-search').parentElement.contains(event.target))$('admin-graph-search-results').classList.add('hidden')});
$('admin-graph-refresh').onclick=()=>loadAdminGraph();
$('admin-create-form').onsubmit=async event=>{event.preventDefault();const form=$('admin-create-form');const button=form.querySelector('button[type="submit"]');button.disabled=true;try{const username=$('admin-new-username').value.trim();const result=await api('/api/admin/accounts',{method:'POST',body:JSON.stringify({name:$('admin-new-name').value,username,password:$('admin-new-password').value})});toast(result.message);form.reset();$('admin-people-search').value=username;$('admin-people-status').value='all';adminPages.people=1;await loadAdminPeople()}catch(error){toast(error.message,true)}finally{button.disabled=false}};
$('admin-people-prev').onclick=()=>{adminPages.people--;loadAdminPeople()};$('admin-people-next').onclick=()=>{adminPages.people++;loadAdminPeople()};
$('admin-posts-prev').onclick=()=>{adminPages.posts--;loadAdminPosts()};$('admin-posts-next').onclick=()=>{adminPages.posts++;loadAdminPosts()};
let adminFilterTimer;
for(const [searchId,filterId,type] of [['admin-people-search','admin-people-status','people'],['admin-posts-search','admin-posts-source','posts']]){
  const refresh=()=>{adminPages[type]=1;type==='people'?loadAdminPeople():loadAdminPosts()};
  $(searchId).oninput=()=>{clearTimeout(adminFilterTimer);adminFilterTimer=setTimeout(refresh,250)};
  $(filterId).onchange=refresh;
}
async function enterApp(user){state.personId=user.person_id;state.role=user.role;state.username=user.username;state.accountId=user.account_id;const admin=user.role==='ADMIN';$('login-screen').classList.add('hidden');document.querySelector('.shell').classList.toggle('admin-mode',admin);document.querySelectorAll('.nav-link:not(.admin-nav)').forEach(el=>el.classList.toggle('hidden',admin));document.querySelectorAll('.admin-nav').forEach(el=>el.classList.toggle('hidden',!admin));document.querySelector('.rightbar').classList.toggle('hidden',admin);$('notification-area').classList.toggle('hidden',admin);if(state.notificationTimer){clearInterval(state.notificationTimer);state.notificationTimer=null}if(admin){$('profile-name').textContent='Quản trị viên';$('profile-subtitle').textContent=`@${user.username}`;$('my-avatar').textContent='AD';$('my-avatar').style.background='#e8dcfb';switchView('admin-users')}else{switchView('feed');await Promise.all([loadProfile(),loadFeed(),loadNotifications(false)]);state.notificationTimer=setInterval(()=>loadNotifications(true),30000)}}
$('login-form').onsubmit=async event=>{event.preventDefault();$('login-error').textContent='';try{const result=await api('/api/auth/login',{method:'POST',body:JSON.stringify({username:$('login-username').value,password:$('login-password').value})});$('login-password').value='';await enterApp(result.user)}catch(error){$('login-error').textContent=error.message}};
$('logout-button').onclick=async()=>{await api('/api/auth/logout',{method:'POST'});setDrawerOpen(false);if(state.notificationTimer)clearInterval(state.notificationTimer);state.notificationTimer=null;state.personId=null;state.role=null;$('notification-area').classList.add('hidden');$('login-screen').classList.remove('hidden');$('login-username').focus()};
(async()=>{try{const result=await api('/api/auth/me');await enterApp(result.user)}catch(error){$('login-screen').classList.remove('hidden')}})();





