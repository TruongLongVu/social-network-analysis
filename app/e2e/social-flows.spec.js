const { test, expect } = require('@playwright/test');
const { randomUUID } = require('node:crypto');
const { execFileSync } = require('node:child_process');
const path = require('node:path');

const token = randomUUID().replaceAll('-', '').slice(0, 10);
const adminUsername = process.env.TEST_ADMIN_USERNAME || 'admin';
const adminPassword = process.env.TEST_ADMIN_PASSWORD;
const userPassword = 'CircleUi!2026';
const nameA = `Circle UI A ${token}`;
const nameB = `Circle UI B ${token}`;
const usernameA = `ui${token}a`;
const usernameB = `ui${token}b`;
const postContent = `CircleUiPost${token} kiểm thử tạo tương tác tìm kiếm`;

test('luồng user và các thao tác Admin được yêu cầu', async ({ page, browser }) => {
  test.skip(!adminPassword, 'Set TEST_ADMIN_PASSWORD to the local demo Admin password.');
  test.setTimeout(120_000);
  const adminContext = page.context();
  const userContext = await browser.newContext();
  const otherUserPage = await userContext.newPage();

  try {
    // Admin: tạo hai tài khoản demo và khóa/mở khóa tài khoản.
    await login(page, adminUsername, adminPassword);
    await page.getByRole('button', { name: 'Đồ thị DB' }).click();
    const graph = page.locator('#admin-graph-canvas');
    await expect(graph.locator('.graph-node').first()).toBeVisible();
    await page.getByRole('button', { name: 'Phóng to sơ đồ' }).click();
    await expect(page.locator('#graph-zoom-level')).toHaveText('120%');
    await page.getByRole('button', { name: 'Đặt lại khung nhìn' }).click();
    await expect(page.locator('#graph-zoom-level')).toHaveText('100%');
    const graphBounds = await graph.boundingBox();
    const initialTransform = await graph.locator('.graph-layer').getAttribute('transform');
    await page.mouse.move(graphBounds.x + 30, graphBounds.y + 30);
    await page.mouse.down();
    await page.mouse.move(graphBounds.x + 65, graphBounds.y + 55);
    await page.mouse.up();
    await expect(graph.locator('.graph-layer')).not.toHaveAttribute('transform', initialTransform);
    await page.getByRole('button', { name: 'Đặt lại khung nhìn' }).click();
    await page.getByRole('button', { name: 'Người dùng', exact: true }).click();
    await page.getByRole('button', { name: 'Người dùng', exact: true }).click();
    await page.locator('#admin-new-name').fill(nameA);
    await page.locator('#admin-new-username').fill(usernameA);
    await page.locator('#admin-new-password').fill(userPassword);
    await page.getByRole('button', { name: 'Thêm người dùng' }).click();
    await page.locator('#admin-people-search').fill(usernameA);
    await expect(page.locator('#admin-people-list')).toContainText(usernameA);

    await page.locator('#admin-new-name').fill(nameB);
    await page.locator('#admin-new-username').fill(usernameB);
    await page.locator('#admin-new-password').fill(userPassword);
    await page.getByRole('button', { name: 'Thêm người dùng' }).click();
    await page.locator('#admin-people-search').fill(usernameB);
    await expect(page.locator('#admin-people-list')).toContainText(usernameB);

    const accountB = page.locator('#admin-people-list .admin-row').filter({ hasText: usernameB });
    await accountB.getByRole('button', { name: 'Khóa' }).click();
    await expect(accountB).toContainText('Đã khóa');

    await otherUserPage.goto('/');
    await otherUserPage.locator('#login-username').fill(usernameB);
    await otherUserPage.locator('#login-password').fill(userPassword);
    await otherUserPage.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(otherUserPage.locator('#login-error')).toContainText('không đúng');
    await expect(otherUserPage.locator('#login-screen')).toBeVisible();

    await accountB.getByRole('button', { name: 'Mở khóa' }).click();
    await expect(accountB).toContainText('Đang hoạt động');

    // User A: đăng nhập, tạo bài và kiểm tra phiên vẫn còn sau khi tải lại.
    await logout(page);
    await login(page, usernameA, userPassword);
    await expect(page.locator('#feed-view')).toBeVisible();
    await page.reload();
    await expect(page.locator('#login-screen')).toBeHidden();
    await expect(page.locator('#feed-view')).toBeVisible();

    await page.locator('#post-content').fill(postContent);
    await page.locator('#submit-post-button').click();
    const testPost = page.locator('#feed-list .post-card').filter({ hasText: postContent });
    await expect(testPost).toBeVisible();

    // Tìm người, gửi lời mời, hủy rồi gửi lại để kiểm tra trạng thái giao diện.
    await page.getByRole('button', { name: /Tìm người dùng/ }).click();
    await page.locator('#search-input').fill(nameB);
    await page.locator('#search-form').getByRole('button', { name: 'Tìm kiếm' }).click();
    const resultB = page.locator('#search-results .person-row').filter({ hasText: nameB });
    await expect(resultB).toBeVisible();
    await resultB.getByRole('button', { name: 'Kết bạn' }).click();
    await expect(resultB.getByRole('button', { name: 'Hủy' })).toBeVisible();
    await resultB.getByRole('button', { name: 'Hủy' }).click();
    await expect(resultB.getByRole('button', { name: 'Kết bạn' })).toBeVisible();
    await resultB.getByRole('button', { name: 'Kết bạn' }).click();
    await expect(resultB.getByRole('button', { name: 'Hủy' })).toBeVisible();
    await resultB.getByRole('button', { name: 'Hủy' }).click();
    await expect(resultB.getByRole('button', { name: 'Kết bạn' })).toBeVisible();

    // User B: tìm A và gửi lời mời; A chấp nhận lời mời đến.
    await logout(page);
    await login(otherUserPage, usernameB, userPassword);
    await expect(otherUserPage.locator('#feed-view')).toBeVisible();
    await otherUserPage.getByRole('button', { name: /Tìm người dùng/ }).click();
    await otherUserPage.locator('#search-input').fill(nameA);
    await otherUserPage.locator('#search-form').getByRole('button', { name: 'Tìm kiếm' }).click();
    const resultA = otherUserPage.locator('#search-results .person-row').filter({ hasText: nameA });
    await expect(resultA.getByRole('button', { name: 'Kết bạn' })).toBeVisible();
    await resultA.getByRole('button', { name: 'Kết bạn' }).click();
    await expect(resultA.getByRole('button', { name: 'Hủy' })).toBeVisible();

    await logout(otherUserPage);
    await login(page, usernameA, userPassword);
    await page.getByRole('button', { name: 'Bạn bè' }).click();
    await page.locator('#inbound-list').getByRole('button', { name: 'Chấp nhận' }).click();
    await expect(page.locator('#friend-list')).toContainText(nameB);

    await login(otherUserPage, usernameB, userPassword);
    await otherUserPage.locator('#notification-button').click();
    await expect(otherUserPage.locator('#notification-list')).toContainText('đã chấp nhận');

    await otherUserPage.getByRole('button', { name: 'Bảng tin' }).click();
    const postAsSeenByB = otherUserPage.locator('#feed-list .post-card').filter({ hasText: postContent });
    await expect(postAsSeenByB).toBeVisible();
    await postAsSeenByB.getByRole('button', { name: /Thích/ }).click();
    await expect(postAsSeenByB.getByRole('button', { name: /Đã thích/ })).toBeDisabled();
    await postAsSeenByB.getByRole('button', { name: /Bình luận/ }).click();
    const commentInput = postAsSeenByB.getByPlaceholder('Viết bình luận...');
    await commentInput.fill(`UI comment ${token}`);
    await postAsSeenByB.getByRole('button', { name: 'Gửi' }).click();
    await expect(postAsSeenByB).toContainText(`UI comment ${token}`);

    // Admin: tìm và xóa bài kiểm thử, xác nhận bài đã biến mất khỏi danh sách.
    await logout(page);
    await login(page, adminUsername, adminPassword);
    await page.getByRole('button', { name: 'Bài viết' }).click();
    await page.locator('#admin-posts-search').fill(`CircleUiPost${token}`);
    const adminPost = page.locator('#admin-post-list .admin-post').filter({ hasText: postContent });
    await expect(adminPost).toBeVisible();
    page.once('dialog', dialog => dialog.accept());
    await adminPost.getByRole('button', { name: 'Xóa bài viết' }).click();
    await expect(adminPost).toHaveCount(0);
    const holdMs = Number(process.env.PLAYWRIGHT_HOLD_MS || 0);
    if (holdMs > 0) await page.waitForTimeout(holdMs);
  } finally {
    await userContext.close();
    if (process.env.CIRCLE_UI_TEST_CLEANUP_VIA_DOCKER === '1') {
      const docker = process.env.DOCKER_EXECUTABLE || 'docker';
      const usernames = `['${usernameA}', '${usernameB}']`;
      const cleanupCypher = `
        MATCH (account:Account)-[:HAS_PROFILE]->(person:Person)
        WHERE account.username IN ${usernames}
        WITH collect(person.id) AS ids
        MATCH (notification:Notification)
        OPTIONAL MATCH (notification)-[:FOR]->(recipient:Person)
        WITH notification, ids, recipient
        WHERE notification.actorId IN ids OR recipient.id IN ids
        DETACH DELETE notification;

        MATCH (account:Account)-[:HAS_PROFILE]->(person:Person)
        WHERE account.username IN ${usernames}
        WITH collect(person.id) AS ids
        MATCH (comment:Comment)
        OPTIONAL MATCH (author:Person)-[:WROTE]->(comment)
        OPTIONAL MATCH (comment)-[:ON_POST]->(post:Post)<-[:POSTED]-(owner:Person)
        WITH comment, ids, author, owner
        WHERE author.id IN ids OR owner.id IN ids
        DETACH DELETE comment;

        MATCH (account:Account)-[:HAS_PROFILE]->(person:Person)
        WHERE account.username IN ${usernames}
        MATCH (person)-[:POSTED]->(post:Post)
        DETACH DELETE post;

        MATCH (account:Account)
        WHERE account.username IN ${usernames}
        OPTIONAL MATCH (account)-[:HAS_PROFILE]->(person:Person)
        DETACH DELETE account, person;
      `;
      const cleanupOutput = execFileSync(docker,
        ['exec', '-i', 'memgraph-platform', 'mgconsole', '--no_history'],
        { input: cleanupCypher, encoding: 'utf8' });
      if (cleanupOutput) process.stdout.write(cleanupOutput);
    } else {
      const python = process.env.PYTHON_EXECUTABLE || path.resolve(__dirname, '..', '.venv', 'Scripts', 'python.exe');
      execFileSync(python, ['e2e/cleanup-fixtures.py'], {
        cwd: path.resolve(__dirname, '..'),
        env: { ...process.env, CIRCLE_UI_TEST_TOKEN: token },
        stdio: 'inherit',
      });
    }
    await adminContext.close();
  }
});

async function login(page, username, password) {
  await page.goto('/');
  if (await page.locator('#login-screen').isVisible()) {
    await page.locator('#login-username').fill(username);
    await page.locator('#login-password').fill(password);
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
  }
  await expect(page.locator('#login-screen')).toBeHidden();
}

async function logout(page) {
  if (await page.locator('#login-screen').isHidden()) {
    await page.locator('#logout-button').click();
    await expect(page.locator('#login-screen')).toBeVisible();
  }
}
